"""Home Assistant client (Phase 22, §3).

REST via `http.client` (TLS verified by default) and a
minimal RFC 6455 WebSocket client for the HA WebSocket
API — both over the stdlib, because `websockets`/`paho`
are not part of the Dayo base image. The bearer token
comes from the credential store via a provider callable
and is never logged or returned in status output.

Implements: ping/config, entity states, service listing
and calls, WebSocket auth, `subscribe_events`, areas and
entity-registry commands, and bounded reconnect attempts.
"""

import base64
import hashlib
import http.client
import json
import os
import socket
import ssl
import time
import urllib.parse

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class HAError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def _ssl_context(verify=True, ca_file=""):
    if verify:
        return ssl.create_default_context(cafile=ca_file or None)
    return ssl._create_unverified_context()  # noqa: SLF001


# ------------------------------------------------------------------- #
# REST client

class HAClient:
    def __init__(self, base_url, token=None, token_provider=None,
                 verify=True, timeout=10):
        parsed = urllib.parse.urlparse(base_url or "")
        if parsed.scheme not in ("http", "https") \
                or not parsed.netloc:
            raise HAError(
                f"invalid Home Assistant URL: {base_url!r} "
                f"(expected http(s)://host[:port])")
        self.scheme = parsed.scheme
        self.host = parsed.hostname
        self.port = parsed.port or (443 if parsed.scheme == "https"
                                    else 80)
        self.prefix = parsed.path.rstrip("/")
        self._token = token
        self._token_provider = token_provider
        self.verify_tls = verify
        self.timeout = timeout
        self.base_url = base_url
        self.last_error = None

    def _auth_token(self):
        if self._token_provider is not None:
            return self._token_provider()
        return self._token

    def _request(self, method, path, body=None):
        target = self.prefix + path
        headers = {"Accept": "application/json"}
        token = self._auth_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        payload = None
        if body is not None:
            payload = json.dumps(body)
            headers["Content-Type"] = "application/json"
        try:
            if self.scheme == "https":
                conn = http.client.HTTPSConnection(
                    self.host, self.port, timeout=self.timeout,
                    context=_ssl_context(self.verify_tls))
            else:
                conn = http.client.HTTPConnection(
                    self.host, self.port, timeout=self.timeout)
            conn.request(method, target, body=payload,
                         headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            status = resp.status
            conn.close()
        except (OSError, http.client.HTTPException) as exc:
            self.last_error = str(exc)
            raise HAError(f"Home Assistant unreachable: "
                          f"{exc}") from exc
        if status >= 400:
            self.last_error = f"HTTP {status}"
            raise HAError(
                f"Home Assistant HTTP {status}: "
                f"{raw[:200].decode(errors='replace')}",
                status=status)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise HAError(f"invalid JSON from Home "
                          f"Assistant: {exc}") from exc

    def ping(self):
        return self._request("GET", "/api/")

    def config(self):
        return self._request("GET", "/api/config")

    def states(self):
        return self._request("GET", "/api/states") or []

    def services(self):
        return self._request("GET", "/api/services") or {}

    def call_service(self, domain, service, entity_id=None,
                     data=None):
        body = {}
        if entity_id:
            body["entity_id"] = entity_id
        if data:
            body.update(data)
        return self._request(
            "POST", f"/api/services/{domain}/{service}",
            body=body)

    def status(self):
        configured = bool(self.base_url)
        result = {"configured": configured,
                  "base_url": self.base_url or None,
                  "tls_verified": bool(
                      self.verify_tls
                      and self.scheme == "https"),
                  "reachable": False, "version": None,
                  "location_name": None,
                  "has_token": self._auth_token() is not None,
                  "last_error": self.last_error,
                  "detail": "not configured — set your Home "
                            "Assistant URL (Dayo invents "
                            "none)" if not configured else ""}
        if configured:
            try:
                cfg = self.config()
                result["reachable"] = True
                result["version"] = cfg.get("version")
                result["location_name"] = cfg.get(
                    "location_name")
                result["last_error"] = None
                if not self._auth_token():
                    result["detail"] = ("reachable but no "
                                        "access token stored "
                                        "— set one with "
                                        "`dayo-home ha "
                                        "set-token`")
            except HAError as exc:
                result["detail"] = str(exc)
                result["last_error"] = str(exc)
        return result


# ------------------------------------------------------------------- #
# Minimal WebSocket client (RFC 6455, client side)

def ws_accept_key(key_b64):
    digest = hashlib.sha1((key_b64 + GUID).encode()).digest()
    return base64.b64encode(digest).decode()


def ws_encode_frame(payload, opcode=0x1, mask=None):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = mask or os.urandom(4)
    header = bytes([0x80 | opcode])
    length = len(payload)
    if length < 126:
        header += bytes([0x80 | length])
    elif length < 65536:
        header += bytes([0x80 | 126]) + length.to_bytes(2, "big")
    else:
        header += bytes([0x80 | 127]) + length.to_bytes(8, "big")
    header += mask
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return header + masked


class _WSReader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def _fill(self, count):
        while len(self.buf) < count:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise HAError("websocket closed by peer")
            self.buf += chunk

    def read_exact(self, count):
        self._fill(count)
        out, self.buf = self.buf[:count], self.buf[count:]
        return out

    def read_frame(self):
        first, second = self.read_exact(2)
        fin = first & 0x80
        opcode = first & 0x0F
        masked = second & 0x80
        length = second & 0x7F
        if length == 126:
            length = int.from_bytes(self.read_exact(2), "big")
        elif length == 127:
            length = int.from_bytes(self.read_exact(8), "big")
        mask = self.read_exact(4) if masked else None
        payload = self.read_exact(length) if length else b""
        if mask:
            payload = bytes(b ^ mask[i % 4]
                            for i, b in enumerate(payload))
        return fin, opcode, payload


class HAWebSocket:
    def __init__(self, base_url, token=None, token_provider=None,
                 verify=True, timeout=10):
        parsed = urllib.parse.urlparse(base_url or "")
        if parsed.scheme not in ("http", "https", "ws", "wss") \
                or not parsed.netloc:
            raise HAError(f"invalid Home Assistant URL: "
                          f"{base_url!r}")
        self.secure = parsed.scheme in ("https", "wss")
        self.host = parsed.hostname
        self.port = parsed.port or (443 if self.secure else 80)
        self.prefix = parsed.path.rstrip("/")
        self._token = token
        self._token_provider = token_provider
        self.verify_tls = verify
        self.timeout = timeout
        self.sock = None
        self.reader = None
        self._next_id = 1
        self.last_error = None
        self.attempts = 0

    def _token_value(self):
        if self._token_provider is not None:
            return self._token_provider()
        return self._token

    def connect(self):
        raw_sock = socket.create_connection(
            (self.host, self.port), timeout=self.timeout)
        if self.secure:
            context = _ssl_context(self.verify_tls)
            raw_sock = context.wrap_socket(
                raw_sock, server_hostname=self.host)
        key = base64.b64encode(os.urandom(16)).decode()
        path = (self.prefix or "") + "/api/websocket"
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n")
        raw_sock.sendall(request.encode())
        reader = _WSReader(raw_sock)
        # Read the HTTP response headers byte-wise via buffer.
        header_bytes = b""
        while b"\r\n\r\n" not in header_bytes:
            chunk = raw_sock.recv(4096)
            if not chunk:
                raise HAError("websocket handshake closed")
            header_bytes += chunk
            if len(header_bytes) > 65536:
                raise HAError("websocket handshake too large")
        head, _, rest = header_bytes.partition(b"\r\n\r\n")
        reader.buf = rest
        status_line = head.split(b"\r\n")[0].decode(
            errors="replace")
        if "101" not in status_line:
            raise HAError(f"websocket upgrade refused: "
                          f"{status_line}")
        headers = {}
        for line in head.decode(errors="replace").split("\r\n")[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                headers[name.strip().lower()] = value.strip()
        if headers.get("sec-websocket-accept") \
                != ws_accept_key(key):
            raise HAError("websocket accept key mismatch")
        self.sock = raw_sock
        self.reader = reader
        return True

    def _send_json(self, payload):
        frame = ws_encode_frame(json.dumps(payload))
        self.sock.sendall(frame)

    def _recv_message(self):
        payload = b""
        while True:
            _fin, opcode, chunk = self.reader.read_frame()
            if opcode == 0x9:      # ping -> pong
                self.sock.sendall(ws_encode_frame(chunk, opcode=0xA))
                continue
            if opcode == 0x8:
                raise HAError("websocket closed by server")
            payload += chunk
            if _fin:
                break
        return json.loads(payload.decode())

    def authenticate(self):
        first = self._recv_message()
        if first.get("type") != "auth_required":
            raise HAError(f"expected auth_required, got "
                          f"{first.get('type')!r}")
        token = self._token_value()
        if not token:
            raise HAError("no Home Assistant access token "
                          "stored")
        self._send_json({"type": "auth",
                         "access_token": token})
        reply = self._recv_message()
        if reply.get("type") != "auth_ok":
            raise HAError("Home Assistant websocket auth "
                          "failed")
        return reply

    def connect_and_auth(self, attempts=3, backoff=0.5):
        last = None
        for attempt in range(1, attempts + 1):
            self.attempts += 1
            try:
                self.close()
                self.connect()
                self.authenticate()
                self.last_error = None
                return True
            except (HAError, OSError) as exc:
                last = exc
                self.last_error = str(exc)
                if attempt < attempts:
                    time.sleep(backoff * attempt)
        raise HAError(f"websocket connect failed after "
                      f"{attempts} attempts: {last}") from last

    def command(self, cmd_type, timeout=10, **fields):
        msg_id = self._next_id
        self._next_id += 1
        self._send_json({"id": msg_id, "type": cmd_type,
                         **fields})
        deadline = time.time() + timeout
        old_timeout = self.sock.gettimeout()
        self.sock.settimeout(timeout)
        try:
            while time.time() < deadline:
                msg = self._recv_message()
                if msg.get("id") == msg_id:
                    if not msg.get("success", True):
                        raise HAError(
                            f"{cmd_type} failed: "
                            f"{msg.get('error')}")
                    return msg.get("result")
        except socket.timeout as exc:
            raise HAError(f"{cmd_type} timed out") from exc
        finally:
            self.sock.settimeout(old_timeout)
        raise HAError(f"{cmd_type}: no reply in time")

    def subscribe_events(self, event_type="state_changed",
                         collect_for=2.0):
        msg_id = self._next_id
        self._next_id += 1
        self._send_json({"id": msg_id, "type": "subscribe_events",
                         "event_type": event_type})
        events = []
        deadline = time.time() + collect_for
        old_timeout = self.sock.gettimeout()
        self.sock.settimeout(max(0.2, collect_for))
        try:
            while time.time() < deadline:
                try:
                    msg = self._recv_message()
                except socket.timeout:
                    break
                if msg.get("id") == msg_id \
                        and msg.get("type") == "result":
                    continue
                if msg.get("type") == "event":
                    events.append(msg.get("event"))
        finally:
            self.sock.settimeout(old_timeout)
        return events

    def areas(self):
        return self.command("config/area_registry/list") or []

    def entity_registry(self):
        return self.command("config/entity_registry/list") or []

    def close(self):
        if self.sock is not None:
            try:
                self.sock.sendall(ws_encode_frame(b"", opcode=0x8))
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
            self.reader = None
