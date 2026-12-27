"""Local device-to-device sharing (Phase 21, §8–§9).

A small authenticated-by-pairing LAN protocol (not
LocalSend/KDE Connect wire-compatible — Dayo devices use
this; discovery of *other* tools is out of scope):

- Discovery: UDP broadcast announce/reply on port 53317.
- Transfer: TCP. Sender presents a 6-digit pairing code
  (shown on the receiver); the receiver's user explicitly
  accepts or rejects; files stream with per-file SHA-256
  verification; filenames are basename-sanitised (no path
  traversal); received files are never executed.
- Side channels over the same paired connection:
  clipboard text (classifier-gated, toggle-gated) and
  device notifications (toggle-gated), plus read-only
  health-report requests when remote policy allows.

No service is ever bound to the public internet by this
module: the receiver binds only when the user starts it,
on the LAN interface/port they choose (default: all
interfaces, documented; loopback in tests).
"""

import hashlib
import json
import secrets
import socket
import threading
import time
from pathlib import Path

from . import audit, clipboard as _clipboard, config as _cfg
from . import devices as _devices

DISCOVERY_PORT = 53317
MAX_TRANSFER_BYTES = 2 * 1024 * 1024 * 1024
MAX_CLIPBOARD_CHARS = 1_000_000


class ShareError(Exception):
    pass


def new_pairing_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def sanitize_filename(name):
    """Basename only; reject traversal/empty/hidden tricks."""
    base = Path(str(name).replace("\\", "/")).name.strip()
    if not base or base in (".", ".."):
        raise ShareError(f"unsafe filename: {name!r}")
    if base.startswith(".dayo") or "/" in base:
        raise ShareError(f"unsafe filename: {name!r}")
    return base


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ------------------------------------------------------------------ #
# Discovery

def _announce_packet(payload):
    return json.dumps({"dayo-share": 1, **payload}).encode()


def discover(timeout=2.0, broadcast_addr="255.255.255.255",
             port=DISCOVERY_PORT, listen_port=None):
    """Broadcast a discovery probe; collect replies."""
    device = _devices.this_device()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    except OSError:
        pass
    sock.bind(("", listen_port or 0))
    sock.settimeout(timeout)
    probe = _announce_packet({
        "type": "probe", "device_id": device["id"],
        "name": device["name"]})
    try:
        sock.sendto(probe, (broadcast_addr, port))
    except OSError as exc:
        raise ShareError(f"discovery send failed: {exc}")
    found = {}
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            data, addr = sock.recvfrom(65536)
        except (socket.timeout, OSError):
            break
        try:
            msg = json.loads(data)
        except ValueError:
            continue
        if msg.get("dayo-share") != 1:
            continue
        if msg.get("type") != "announce":
            continue
        if msg.get("device_id") == device["id"]:
            continue
        found[msg.get("device_id")] = {
            "device_id": msg.get("device_id"),
            "name": msg.get("name", "unknown"),
            "host": addr[0], "port": msg.get("port"),
            "last_seen": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                       time.gmtime()),
        }
    sock.close()
    return sorted(found.values(), key=lambda d: d["name"])


class DiscoveryResponder(threading.Thread):
    """Replies to probes while running (user-started only)."""

    def __init__(self, port=DISCOVERY_PORT, share_port=53318,
                 bind_host=""):
        super().__init__(daemon=True)
        self.port = port
        self.share_port = share_port
        self.bind_host = bind_host
        self._halt = threading.Event()
        self.sock = None

    def stop(self):
        self._halt.set()
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass

    def run(self):
        device = _devices.this_device()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET,
                            socket.SO_BROADCAST, 1)
        except OSError:
            pass
        sock.bind((self.bind_host, self.port))
        sock.settimeout(0.5)
        self.sock = sock
        while not self._halt.is_set():
            try:
                data, addr = sock.recvfrom(65536)
            except (socket.timeout, OSError):
                continue
            try:
                msg = json.loads(data)
            except ValueError:
                continue
            if msg.get("dayo-share") != 1 \
                    or msg.get("type") != "probe":
                continue
            if msg.get("device_id") == device["id"]:
                continue
            reply = _announce_packet({
                "type": "announce",
                "device_id": device["id"],
                "name": device["name"],
                "port": self.share_port})
            try:
                sock.sendto(reply, addr)
            except OSError:
                continue
        sock.close()


# ------------------------------------------------------------------ #
# Transfer protocol (newline JSON headers + raw file bytes)

class _Reader:
    """Buffered line/exact reader so JSON headers and raw
    file bytes never bleed into each other."""

    def __init__(self, conn):
        self.conn = conn
        self.buf = b""

    def readline(self, limit=65536):
        while b"\n" not in self.buf:
            chunk = self.conn.recv(4096)
            if not chunk:
                break
            self.buf += chunk
            if len(self.buf) > limit:
                raise ShareError("header too large")
        line, _, rest = self.buf.partition(b"\n")
        self.buf = rest
        return line

    def read_chunk(self, want):
        if self.buf:
            chunk, self.buf = self.buf[:want], self.buf[want:]
            return chunk
        return self.conn.recv(want)


def _readline(conn, limit=65536):
    reader = _Reader(conn)
    line = reader.readline(limit)
    return line, reader.buf


def _send_line(conn, payload):
    conn.sendall(json.dumps(payload).encode() + b"\n")


def _recv_exact(conn, count, leftover=b""):
    chunks = [leftover] if leftover else []
    remaining = count - len(leftover)
    while remaining > 0:
        chunk = conn.recv(min(1 << 20, remaining))
        if not chunk:
            raise ShareError("connection closed mid-file")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)[:count]


class Receiver(threading.Thread):
    """Accepts one (or a few) transfers. `prompt(offer)` must
    return True to accept; the pairing code is generated by
    the caller and shown to the receiving user."""

    def __init__(self, dest_dir, port=53318, host="",
                 pair_code=None, prompt=None, payload_handler=None,
                 max_transfers=1, timeout=120):
        super().__init__(daemon=True)
        self.dest = Path(dest_dir)
        self.port = port
        self.host = host
        self.code = pair_code or new_pairing_code()
        self.prompt = prompt or (lambda offer: False)
        self.payload_handler = payload_handler
        self.max_transfers = max_transfers
        self.timeout = timeout
        self.results = []
        self._halt = threading.Event()
        self.sock = None
        self.bound_port = None

    def stop(self):
        self._halt.set()
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass

    def run(self):
        self.dest.mkdir(parents=True, exist_ok=True)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.listen(4)
        sock.settimeout(0.5)
        self.sock = sock
        self.bound_port = sock.getsockname()[1]
        count = 0
        while count < self.max_transfers \
                and not self._halt.is_set():
            try:
                conn, addr = sock.accept()
            except (socket.timeout, OSError):
                continue
            count += 1
            try:
                result = self._handle(conn, addr)
                self.results.append(result)
            except (ShareError, OSError) as exc:
                self.results.append(
                    {"ok": False, "error": str(exc)[:300]})
            finally:
                conn.close()
        sock.close()

    def _handle(self, conn, addr):
        conn.settimeout(self.timeout)
        reader = _Reader(conn)
        line = reader.readline()
        offer = json.loads(line.decode())
        if offer.get("dayo-share") != 1:
            raise ShareError("not a Dayo share offer")
        code_ok = secrets.compare_digest(
            str(offer.get("code", "")), self.code)
        offer["_code_ok"] = code_ok
        offer["_from"] = f"{addr[0]}:{addr[1]}"
        accepted = bool(code_ok and self.prompt(offer))
        _send_line(conn, {"type": "accept" if accepted
                          else "reject",
                          "reason": "" if code_ok else
                          "pairing code mismatch"})
        audit.record("share.offer",
                     f"from {offer.get('name')}",
                     accepted=accepted, code_ok=code_ok,
                     kind=offer.get("kind", "files"))
        if not accepted:
            return {"ok": False, "rejected": True,
                    "code_ok": code_ok}
        kind = offer.get("kind", "files")
        if kind == "files":
            return self._receive_files(reader, offer)
        # clipboard / notification / health-request payloads
        payload = offer.get("payload") or {}
        if self.payload_handler:
            handled = self.payload_handler(kind, payload,
                                           offer)
        else:
            handled = {"stored": False,
                       "reason": "no payload handler"}
        _send_line(conn, {"type": "done", "result": handled})
        return {"ok": True, "kind": kind, **(handled or {})}

    def _receive_files(self, reader, offer):
        conn = reader.conn
        saved = []
        for spec in offer.get("files") or []:
            name = sanitize_filename(spec.get("name", ""))
            size = int(spec.get("size", 0))
            if size < 0 or size > MAX_TRANSFER_BYTES:
                raise ShareError(
                    f"file too large: {name} ({size} bytes)")
            # Per-file header line sent by the sender.
            header = json.loads(reader.readline().decode())
            if header.get("type") != "file" \
                    or sanitize_filename(header.get("name", "")) \
                    != name:
                raise ShareError("file header mismatch")
            digest = hashlib.sha256()
            dest_path = self.dest / name
            counter = 1
            while dest_path.exists():
                dest_path = self.dest / \
                    f"{Path(name).stem}-{counter}" \
                    f"{Path(name).suffix}"
                counter += 1
            remaining = size
            with dest_path.open("wb") as fh:
                while remaining > 0:
                    chunk = reader.read_chunk(
                        min(1 << 20, remaining))
                    if not chunk:
                        raise ShareError(
                            "connection closed mid-file")
                    fh.write(chunk)
                    digest.update(chunk)
                    remaining -= len(chunk)
            ok = secrets.compare_digest(
                digest.hexdigest(), spec.get("sha256", ""))
            if not ok:
                dest_path.unlink(missing_ok=True)
                raise ShareError(
                    f"hash mismatch for {name} — file "
                    f"discarded")
            saved.append({"name": name,
                          "saved_as": dest_path.name,
                          "size": size, "sha256": ok})
            audit.record("share.received", name,
                         size=size, verified=True)
        _send_line(conn, {"type": "done",
                          "files": saved})
        _devices.touch(offer.get("device_id", ""))
        return {"ok": True, "files": saved}


def send_files(host, port, paths, code, sender_name=None,
               sender_id=None, timeout=120):
    """Send files to a Receiver. `code` must match the code
    shown on the receiver (user-compared pairing)."""
    files = []
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            raise ShareError(f"not a file: {path}")
        files.append({"name": path.name,
                      "size": path.stat().st_size,
                      "sha256": sha256_file(path),
                      "_path": str(path)})
    device = _devices.this_device()
    offer = {"dayo-share": 1, "type": "offer", "kind": "files",
             "code": str(code),
             "device_id": sender_id or device["id"],
             "name": sender_name or device["name"],
             "files": [{k: v for k, v in f.items()
                        if not k.startswith("_")}
                       for f in files]}
    return _send_offer(host, port, offer, files, timeout)


def send_payload(host, port, kind, payload, code,
                 sender_name=None, sender_id=None,
                 timeout=60):
    """Clipboard/notification/health payloads over the same
    paired channel (kind validated by the receiver's
    handler + toggles)."""
    device = _devices.this_device()
    offer = {"dayo-share": 1, "type": "offer", "kind": kind,
             "code": str(code),
             "device_id": sender_id or device["id"],
             "name": sender_name or device["name"],
             "payload": payload}
    return _send_offer(host, port, offer, [], timeout)


def _send_offer(host, port, offer, files, timeout):
    try:
        conn = socket.create_connection((host, int(port)),
                                        timeout=timeout)
    except OSError as exc:
        raise ShareError(f"connect failed: {exc}")
    try:
        conn.settimeout(timeout)
        _send_line(conn, offer)
        line, _left = _readline(conn)
        reply = json.loads(line.decode())
        if reply.get("type") != "accept":
            audit.record("share.rejected",
                         offer.get("name", ""),
                         reason=reply.get("reason", ""))
            return {"ok": False, "rejected": True,
                    "reason": reply.get("reason", "rejected")}
        for spec in files:
            data = Path(spec["_path"]).read_bytes()
            _send_line(conn, {"type": "file",
                              "name": spec["name"],
                              "size": spec["size"]})
            conn.sendall(data)
        line, _left = _readline(conn)
        done = json.loads(line.decode())
        audit.record("share.sent",
                     offer.get("name", ""),
                     kind=offer.get("kind", "files"))
        return {"ok": True, "reply": done}
    finally:
        conn.close()
