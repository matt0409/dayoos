"""MQTT 3.1.1 client (Phase 22, §4).

Minimal stdlib implementation (socket + ssl) — `paho-mqtt`
is not in the Dayo base image. Supports CONNECT with
username/password, TLS with certificate verification,
SUBSCRIBE, PUBLISH QoS 0/1, PING, HA MQTT discovery
payload parsing, and bounded reconnect. Publishing is
allowlist-gated by config prefixes: Dayo never publishes
to unknown topics. Dayo runs no broker and never exposes
one; point this at a broker you operate (e.g. Mosquitto
on your LAN).
"""

import json
import socket
import ssl
import time


class MqttError(Exception):
    pass


class MqttAuthError(MqttError):
    pass


def _enc_len(value):
    out = bytearray()
    while True:
        digit = value % 128
        value //= 128
        if value:
            out.append(digit | 0x80)
        else:
            out.append(digit)
            return bytes(out)


def _enc_utf8(text):
    raw = text.encode("utf-8")
    return len(raw).to_bytes(2, "big") + raw


def _dec_len(buf, pos):
    multiplier = 1
    value = 0
    while True:
        digit = buf[pos]
        pos += 1
        value += (digit & 0x7F) * multiplier
        if not (digit & 0x80):
            return value, pos
        multiplier *= 128


class _Reader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def read_exact(self, count):
        while len(self.buf) < count:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise MqttError("broker closed connection")
            self.buf += chunk
        out, self.buf = self.buf[:count], self.buf[count:]
        return out

    def read_packet(self):
        first = self.read_exact(1)[0]
        length_bytes = b""
        while True:
            byte = self.read_exact(1)
            length_bytes += byte
            if not (byte[0] & 0x80):
                break
            if len(length_bytes) > 4:
                raise MqttError("malformed remaining length")
        length, _ = _dec_len(length_bytes, 0)
        body = self.read_exact(length) if length else b""
        return first >> 4, first & 0x0F, body


def validate_publish_topic(topic):
    if not topic or "+" in topic or "#" in topic:
        raise MqttError(f"invalid publish topic: {topic!r} "
                        f"(wildcards are subscribe-only)")
    if len(topic.encode()) > 65535:
        raise MqttError("publish topic too long")
    return topic


def check_publish_allowed(topic, prefixes):
    """True only when topic is under a configured prefix.

    Prefix entries may end with '/#' or '/'; matching is
    on a path boundary so 'home/x' does not allow
    'home2/x'."""
    validate_publish_topic(topic)
    for prefix in prefixes or []:
        clean = str(prefix).strip()
        if clean.endswith("/#"):
            clean = clean[:-1].rstrip("/")
        elif clean.endswith("#"):
            clean = clean[:-1].rstrip("/")
        clean = clean.rstrip("/")
        if not clean:
            continue
        if topic == clean or topic.startswith(clean + "/"):
            return True
    return False


def parse_discovery(topic, payload):
    """Parse an HA MQTT discovery config message.

    Matches homeassistant/<component>/<object_id>/config.
    Returns a device record dict or None. Fields come only
    from the payload itself — nothing invented."""
    parts = str(topic).split("/")
    if len(parts) != 4 or parts[0] != "homeassistant" \
            or parts[3] != "config":
        return None
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    return {
        "component": parts[1],
        "object_id": parts[2],
        "name": data.get("name") or parts[2],
        "manufacturer": data.get("manufacturer"),
        "model": data.get("model"),
        "unique_id": data.get("unique_id"),
        "identifiers": data.get("identifiers"),
        "state_topic": data.get("state_topic"),
        "command_topic": data.get("command_topic"),
        "availability_topic": data.get("availability_topic"),
        "source": "mqtt-discovery",
        "topic": topic,
    }


class MqttClient:
    def __init__(self, host, port=1883, username="",
                 password=None, use_tls=False, verify=True,
                 ca_file="", client_id="dayo-smarthome",
                 keepalive=60, timeout=10):
        self.host = host
        self.port = int(port)
        self.username = username or ""
        self._password = password
        self.use_tls = bool(use_tls)
        self.verify_tls = bool(verify)
        self.ca_file = ca_file or ""
        self.client_id = client_id or "dayo-smarthome"
        self.keepalive = int(keepalive)
        self.timeout = timeout
        self.sock = None
        self.reader = None
        self._packet_id = 1
        self._subscribed = set()
        self._queued = []
        self.last_error = None
        self.attempts = 0

    # -- connection --------------------------------------------------- #
    def connect(self):
        if not self.host:
            raise MqttError("no MQTT broker host configured")
        sock = socket.create_connection(
            (self.host, self.port), timeout=self.timeout)
        if self.use_tls:
            if self.verify_tls:
                context = ssl.create_default_context(
                    cafile=self.ca_file or None)
            else:
                context = ssl._create_unverified_context()  # noqa: SLF001
            sock = context.wrap_socket(sock,
                                       server_hostname=self.host)
        self.sock = sock
        self.reader = _Reader(sock)
        flags = 0x02  # clean session
        if self.username:
            flags |= 0x80
        if self._password is not None:
            flags |= 0x40
        variable = _enc_utf8("MQTT") + bytes([0x04, flags]) \
            + self.keepalive.to_bytes(2, "big")
        payload = _enc_utf8(self.client_id)
        if flags & 0x80:
            payload += _enc_utf8(self.username)
        if flags & 0x40:
            payload += _enc_utf8(self._password)
        body = variable + payload
        sock.sendall(bytes([0x10]) + _enc_len(len(body)) + body)
        ptype, _flags, reply = self.reader.read_packet()
        if ptype != 2 or len(reply) < 2:
            raise MqttError("unexpected CONNACK from broker")
        rc = reply[1]
        if rc == 0:
            self.last_error = None
            return True
        reasons = {1: "unacceptable protocol version",
                   2: "identifier rejected",
                   3: "broker unavailable",
                   4: "bad username/password",
                   5: "not authorized"}
        message = reasons.get(rc, f"CONNACK rc={rc}")
        if rc in (4, 5):
            raise MqttAuthError(message)
        raise MqttError(message)

    def connect_with_retry(self, attempts=3, backoff=1.0):
        last = None
        for attempt in range(1, attempts + 1):
            self.attempts += 1
            try:
                self.close()
                self.connect()
                # Re-subscribe after reconnect.
                for topic in list(self._subscribed):
                    self.subscribe(topic)
                return True
            except (MqttError, OSError) as exc:
                last = exc
                self.last_error = str(exc)
                if attempt < attempts:
                    time.sleep(backoff * attempt)
        raise MqttError(f"MQTT connect failed after "
                        f"{attempts} attempts: {last}") from last

    # -- operations --------------------------------------------------- #
    def _next_packet_id(self):
        pid = self._packet_id
        self._packet_id = pid + 1 if pid < 65535 else 1
        return pid

    def subscribe(self, topic_filter):
        if not topic_filter:
            raise MqttError("empty subscribe topic")
        pid = self._next_packet_id()
        body = pid.to_bytes(2, "big") \
            + _enc_utf8(topic_filter) + bytes([0x00])
        self.sock.sendall(bytes([0x82]) + _enc_len(len(body))
                          + body)
        self._subscribed.add(topic_filter)
        # Wait for SUBACK (skipping any interleaved messages
        # is unsafe mid-handshake; brokers answer promptly).
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            ptype, _flags, reply = self.reader.read_packet()
            if ptype == 9:  # SUBACK
                if len(reply) >= 3 \
                        and reply[0:2] == pid.to_bytes(2, "big"):
                    granted = reply[2]
                    if granted == 0x80:
                        self._subscribed.discard(topic_filter)
                        raise MqttError(
                            f"broker refused subscription "
                            f"{topic_filter!r}")
                    return granted
                continue
            if ptype == 3:  # PUBLISH arrived first; queue it
                self._queued.append(
                    self._decode_publish(_flags, reply))
                continue
        raise MqttError("SUBACK timeout")


    def _decode_publish(self, flags, body):
        pos = 0
        topic_len = int.from_bytes(body[pos:pos + 2], "big")
        pos += 2
        topic = body[pos:pos + topic_len].decode(
            errors="replace")
        pos += topic_len
        qos = (flags >> 1) & 0x03
        if qos > 0:
            pos += 2  # packet id
        return (topic, body[pos:])

    def publish(self, topic, payload, retain=False, qos=0):
        validate_publish_topic(topic)
        if qos not in (0, 1):
            raise MqttError("only QoS 0/1 publish supported")
        if isinstance(payload, str):
            payload = payload.encode()
        first = 0x30 | (qos << 1) | (0x01 if retain else 0x00)
        body = _enc_utf8(topic)
        pid = None
        if qos == 1:
            pid = self._next_packet_id()
            body += pid.to_bytes(2, "big")
        body += payload
        self.sock.sendall(bytes([first]) + _enc_len(len(body))
                          + body)
        if qos == 1:
            deadline = time.time() + self.timeout
            while time.time() < deadline:
                ptype, _flags, reply = self.reader.read_packet()
                if ptype == 4 and reply[:2] == \
                        pid.to_bytes(2, "big"):
                    return True
                if ptype == 3:
                    self._queued.append(
                        self._decode_publish(_flags, reply))
            raise MqttError("PUBACK timeout")
        return True

    def poll(self, timeout=0.3):
        """Collect inbound messages for up to `timeout`s."""
        messages = []
        if self._queued:
            messages.extend(self._queued)
            self._queued = []
        old = self.sock.gettimeout()
        self.sock.settimeout(timeout)
        try:
            ptype, flags, body = self.reader.read_packet()
        except (socket.timeout, TimeoutError):
            return messages
        finally:
            self.sock.settimeout(old)
        # Handle the first packet, then drain buffered extras
        # non-blockingly.
        pending = [(ptype, flags, body)]
        while pending:
            ptype, flags, body = pending.pop(0)
            if ptype == 3:  # PUBLISH
                qos = (flags >> 1) & 0x03
                if qos == 1:
                    tlen = int.from_bytes(body[0:2], "big")
                    pid = body[2 + tlen:4 + tlen]
                    self.sock.sendall(
                        bytes([0x40, 0x02]) + pid)
                messages.append(self._decode_publish(flags, body))
            elif ptype == 13:  # PINGRESP — keepalive ok
                pass
            # Drain anything already buffered.
            while self.reader.buf:
                try:
                    pending.append(self.reader.read_packet())
                except MqttError:
                    break
        return messages

    def ping(self):
        self.sock.sendall(b"\xC0\x00")

    def disconnect(self):
        try:
            self.sock.sendall(b"\xE0\x00")
        except OSError:
            pass
        self.close()

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
            self.reader = None

    @property
    def subscribed(self):
        return sorted(self._subscribed)

