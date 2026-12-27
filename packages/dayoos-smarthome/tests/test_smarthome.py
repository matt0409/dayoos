"""Phase 22 Dayo Smart Home tests.

Protocol clients are proven against local stubs: a stub
Home Assistant (REST + WebSocket), a stub MQTT broker
(real MQTT 3.1.1 frames), and a stub SSDP responder.
Stub-sourced entities exist only inside these tests and
are asserted to be labelled by source — never presented
as real household devices. Physical hardware validation
(Zigbee coordinator, Matter, BLE devices, real HA/Mosquitto)
remains untested in this sandbox.
"""

import base64
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-smarthome"
for extra in ("dayoos-smarthome", "dayoos-cloud",
              "dayoos-devices", "dayoos-ai",
              "dayoos-maintenance"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_home import (audit, automations, bluetooth_link,  # noqa: E402
                       config, credentials, discovery, engine,
                       homeassistant as ha, matter, mqtt,
                       safety, zigbee)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "HOME": str(base / "home"),
        "DAYO_SMARTHOME_HOME": str(base / "conf"),
        "DAYO_SMARTHOME_DATA": str(base / "data"),
        "XDG_CONFIG_HOME": str(base / "xdg"),
        "XDG_DATA_HOME": str(base / "xdgdata"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    (base / "home").mkdir(parents=True, exist_ok=True)
    return base


STATES = [
    {"entity_id": "light.kitchen", "state": "off",
     "attributes": {"friendly_name": "Kitchen Light"}},
    {"entity_id": "lock.front_door", "state": "locked",
     "attributes": {"friendly_name": "Front Door Lock"}},
    {"entity_id": "scene.movie_night", "state": "inactive",
     "attributes": {"friendly_name": "Movie Night"}},
    {"entity_id": "automation.morning", "state": "on",
     "attributes": {"friendly_name": "Morning Routine",
                    "last_triggered": "2026-12-27T07:00:00Z"}},
    {"entity_id": "camera.porch", "state": "idle",
     "attributes": {"friendly_name": "Porch Camera"}},
    {"entity_id": "sensor.old", "state": "unavailable",
     "attributes": {"friendly_name": "Old Sensor"}},
]


class _HAHandler(BaseHTTPRequestHandler):
    calls = []
    fail_next_call = False

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        type(self).calls.append(("GET", self.path))
        if self.headers.get("Authorization") \
                != "Bearer test-token":
            return self._json(401, {"message": "unauthorized"})
        if self.path == "/api/":
            return self._json(200, {"message": "API running"})
        if self.path == "/api/config":
            return self._json(200, {"version": "2026.1",
                                    "location_name": "TestHome"})
        if self.path == "/api/states":
            return self._json(200, STATES)
        if self.path == "/api/services":
            return self._json(200, {"light": {"turn_on": {}}})
        return self._json(404, {})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        type(self).calls.append(("POST", self.path, body))
        if type(self).fail_next_call:
            type(self).fail_next_call = False
            return self._json(500, {"message": "boom"})
        if self.path.startswith("/api/services/"):
            return self._json(200, [{
                "entity_id": body.get("entity_id"),
                "state": "on"}])
        return self._json(404, {})


def _start_ha(case):
    _HAHandler.calls = []
    _HAHandler.fail_next_call = False
    server = ThreadingHTTPServer(("127.0.0.1", 0), _HAHandler)
    thread = threading.Thread(target=server.serve_forever,
                              daemon=True)
    thread.start()
    case.addCleanup(server.shutdown)
    return f"http://127.0.0.1:{server.server_address[1]}"


def _ha_cfg(base_url):
    return {"homeassistant": {"enabled": True,
                              "base_url": base_url,
                              "verify_tls": True}}


# ------------------------------------------------------------------- #
# Stub MQTT broker (real MQTT frames)

def _enc_len(value):
    out = bytearray()
    while True:
        digit = value % 128
        value //= 128
        out.append(digit | 0x80 if value else digit)
        if not value:
            return bytes(out)


def _enc_utf8(text):
    raw = text.encode()
    return len(raw).to_bytes(2, "big") + raw


class _StubBroker:
    def __init__(self, password="s3cret"):
        self.password = password
        self.published = []
        self.subscribed = []
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET,
                             socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(4)
        self.port = self.sock.getsockname()[1]
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._serve,
                                       daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self._stop.set()
        try:
            self.sock.close()
        except OSError:
            pass

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,),
                             daemon=True).start()

    def _handle(self, conn):
        conn.settimeout(10)
        buf = [b""]

        def exact(n):
            while len(buf[0]) < n:
                chunk = conn.recv(65536)
                if not chunk:
                    raise EOFError
                buf[0] += chunk
            out, buf[0] = buf[0][:n], buf[0][n:]
            return out

        def packet():
            first = exact(1)[0]
            length, mult = 0, 1
            while True:
                byte = exact(1)[0]
                length += (byte & 0x7F) * mult
                mult *= 128
                if not (byte & 0x80):
                    break
            return first >> 4, first & 0x0F, \
                (exact(length) if length else b"")

        try:
            ptype, _f, body = packet()
            if ptype != 1:
                return
            pos = 0
            plen = int.from_bytes(body[pos:pos + 2], "big")
            pos += 2 + plen
            flags = body[pos + 1]
            pos += 4
            cidlen = int.from_bytes(body[pos:pos + 2], "big")
            pos += 2 + cidlen
            user = pw = None
            if flags & 0x80:
                ulen = int.from_bytes(body[pos:pos + 2], "big")
                pos += 2
                user = body[pos:pos + ulen].decode()
                pos += ulen
            if flags & 0x40:
                plen2 = int.from_bytes(body[pos:pos + 2], "big")
                pos += 2
                pw = body[pos:pos + plen2].decode()
                pos += plen2
            rc = 0 if pw == self.password else 4
            conn.sendall(bytes([0x20, 0x02, 0x00, rc]))
            if rc != 0:
                return
            while True:
                ptype, flags, body = packet()
                if ptype == 8:  # SUBSCRIBE
                    pid = body[:2]
                    tlen = int.from_bytes(body[2:4], "big")
                    topic = body[4:4 + tlen].decode()
                    self.subscribed.append(topic)
                    conn.sendall(bytes([0x90, 0x03]) + pid
                                 + bytes([0x00]))
                elif ptype == 3:  # PUBLISH
                    tlen = int.from_bytes(body[:2], "big")
                    topic = body[2:2 + tlen].decode()
                    rest = body[2 + tlen:]
                    qos = (flags >> 1) & 0x03
                    if qos:
                        pid, payload = rest[:2], rest[2:]
                        conn.sendall(bytes([0x40, 0x02]) + pid)
                    else:
                        payload = rest
                    self.published.append((topic, payload))
                elif ptype == 12:
                    conn.sendall(b"\xd0\x00")
                elif ptype == 14:
                    return
        except (EOFError, OSError):
            return
        finally:
            try:
                conn.close()
            except OSError:
                pass


class ConfigSafetyCredentialTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_defaults_all_off(self):
        cfg = config.load_config()
        for key in config.PRIVACY_KEYS:
            self.assertFalse(config.privacy_enabled(cfg, key))
        self.assertEqual(cfg["homeassistant"]["base_url"], "")
        self.assertEqual(cfg["mqtt"]["host"], "")
        self.assertEqual(cfg["mqtt"]["publish_prefixes"], [])
        self.assertFalse(cfg["camera_grant"])

    def test_token_never_on_disk(self):
        credentials.set_secret(credentials.HA_TOKEN_KEY,
                               "test-token")
        cfg = config.load_config()
        cfg["homeassistant"]["base_url"] = \
            "http://127.0.0.1:8123"
        config.save_config(cfg)
        self.assertNotIn("test-token",
                         config.config_path().read_text())
        audit.record("x", "y", token="test-token")
        self.assertNotIn("test-token",
                         audit.audit_path().read_text())
        self.assertEqual(credentials.backend(), "memory")

    def test_safety_classification(self):
        self.assertEqual(safety.classify(
            "lock", "unlock")["risk"], "high")
        self.assertEqual(safety.classify(
            "alarm_control_panel", "arm_away")["risk"],
            "high")
        self.assertEqual(safety.classify(
            "cover", "open_cover", "cover.garage",
            {"device_class": "garage"})["risk"], "high")
        self.assertEqual(safety.classify(
            "water_heater", "set_temperature")["risk"],
            "high")
        self.assertEqual(safety.classify(
            "light", "turn_on")["risk"], "low")
        self.assertEqual(safety.classify(
            "camera", "snapshot")["risk"], "blocked")
        granted = safety.classify("camera", "snapshot",
                                  camera_grant=True)
        self.assertEqual(granted["risk"], "medium")
        self.assertTrue(granted["requires_confirmation"])
        self.assertEqual(safety.classify(
            "climate", "set_temperature")["risk"], "high")
        self.assertEqual(safety.classify(
            "something_new", "activate")["risk"], "medium")


class HomeAssistantRestTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.url = _start_ha(self)
        credentials.set_secret(credentials.HA_TOKEN_KEY,
                               "test-token")

    def test_ping_states_service(self):
        client = engine.make_ha_client(_ha_cfg(self.url))
        self.assertEqual(client.ping()["message"],
                         "API running")
        states = client.states()
        self.assertEqual(len(states), len(STATES))
        result = client.call_service(
            "light", "turn_on", "light.kitchen")
        self.assertEqual(result[0]["state"], "on")
        methods = [c[0] for c in _HAHandler.calls]
        self.assertEqual(methods[-1], "POST")

    def test_401_surfaces(self):
        client = ha.HAClient(self.url, token="wrong")
        with self.assertRaises(ha.HAError) as ctx:
            client.ping()
        self.assertEqual(ctx.exception.status, 401)

    def test_status_hides_token(self):
        client = engine.make_ha_client(_ha_cfg(self.url))
        status = client.status()
        self.assertTrue(status["reachable"])
        self.assertNotIn("test-token", json.dumps(status))

    def test_control_low_risk_executes(self):
        result = engine.control(
            "light", "turn_on", "light.kitchen",
            config=_ha_cfg(self.url))
        self.assertTrue(result["executed"], result)
        self.assertEqual(result["risk"], "low")

    def test_control_high_risk_needs_confirmation(self):
        refused = engine.control(
            "lock", "unlock", "lock.front_door",
            config=_ha_cfg(self.url))
        self.assertFalse(refused["executed"])
        self.assertTrue(refused["needs_confirmation"])
        posts = [c for c in _HAHandler.calls
                 if c[0] == "POST"]
        self.assertEqual(posts, [])
        done = engine.control(
            "lock", "unlock", "lock.front_door",
            confirm=True, config=_ha_cfg(self.url))
        self.assertTrue(done["executed"], done)

    def test_control_camera_blocked(self):
        result = engine.control(
            "camera", "snapshot", "camera.porch",
            confirm=True, config=_ha_cfg(self.url))
        self.assertFalse(result["executed"])
        self.assertTrue(result["blocked"])

    def test_ha_failure_reported_honestly(self):
        _HAHandler.fail_next_call = True
        result = engine.control(
            "light", "turn_on", "light.kitchen",
            config=_ha_cfg(self.url))
        self.assertFalse(result["executed"])
        self.assertIn("failure", result["detail"])


class HomeAssistantWebSocketTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.received = []
        ready = threading.Event()

        def broker():
            srv = socket.socket()
            srv.setsockopt(socket.SOL_SOCKET,
                           socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            broker.port = srv.getsockname()[1]
            ready.set()
            conn, _ = srv.accept()
            conn.settimeout(10)
            req = b""
            while b"\r\n\r\n" not in req:
                req += conn.recv(4096)
            key = [l.split(":", 1)[1].strip()
                   for l in req.decode().split("\r\n")
                   if l.lower().startswith(
                       "sec-websocket-key")][0]
            accept = base64.b64encode(hashlib.sha1(
                (key + ha.GUID).encode()).digest()).decode()
            conn.sendall((
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode())

            def frame(payload):
                raw = payload.encode()
                ln = len(raw)
                hdr = bytes([0x81])
                if ln < 126:
                    hdr += bytes([ln])
                elif ln < 65536:
                    hdr += bytes([126]) + ln.to_bytes(2, "big")
                else:
                    hdr += bytes([127]) + ln.to_bytes(8, "big")
                return hdr + raw

            conn.sendall(frame(json.dumps(
                {"type": "auth_required",
                 "ha_version": "2026.1"})))
            buf = [b""]

            def exact(n):
                while len(buf[0]) < n:
                    chunk = conn.recv(65536)
                    if not chunk:
                        raise EOFError
                    buf[0] += chunk
                out, buf[0] = buf[0][:n], buf[0][n:]
                return out

            def recv_msg():
                payload = b""
                while True:
                    head = exact(2)
                    fin, op = head[0] & 0x80, head[0] & 0x0F
                    ln = head[1] & 0x7F
                    masked = head[1] & 0x80
                    if ln == 126:
                        ln = int.from_bytes(exact(2), "big")
                    elif ln == 127:
                        ln = int.from_bytes(exact(8), "big")
                    mask = exact(4) if masked else None
                    pl = exact(ln) if ln else b""
                    if mask:
                        pl = bytes(b ^ mask[i % 4]
                                   for i, b in enumerate(pl))
                    if op == 8:
                        raise EOFError
                    payload += pl
                    if fin:
                        return json.loads(payload.decode())

            try:
                while True:
                    msg = recv_msg()
                    self.received.append(msg)
                    if msg.get("type") == "auth":
                        ok = msg.get("access_token") \
                            == "test-token"
                        conn.sendall(frame(json.dumps(
                            {"type": "auth_ok"} if ok else
                            {"type": "auth_invalid"})))
                    elif msg.get("type") == "subscribe_events":
                        conn.sendall(frame(json.dumps({
                            "id": msg["id"], "type": "result",
                            "success": True, "result": None})))
                        time.sleep(0.15)
                        conn.sendall(frame(json.dumps({
                            "id": msg["id"], "type": "event",
                            "event": {
                                "event_type": "state_changed",
                                "data": {"entity_id":
                                         "light.kitchen"}}})))
                    elif msg.get(
                            "type") == "config/area_registry/list":
                        conn.sendall(frame(json.dumps({
                            "id": msg["id"], "type": "result",
                            "success": True,
                            "result": [{"area_id": "kitchen",
                                        "name": "Kitchen"}]})))
            except (EOFError, OSError):
                pass
            conn.close()
            srv.close()

        self.thread = threading.Thread(target=broker,
                                       daemon=True)
        self.thread.start()
        self.assertTrue(ready.wait(5))
        self.addCleanup(self.thread.join, 5)
        self.ws_url = f"http://127.0.0.1:{broker.port}"

    def test_auth_subscribe_areas(self):
        ws = ha.HAWebSocket(self.ws_url, token="test-token")
        self.assertTrue(ws.connect_and_auth())
        events = ws.subscribe_events("state_changed",
                                     collect_for=1.0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["entity_id"],
                         "light.kitchen")
        self.assertEqual(ws.areas()[0]["name"], "Kitchen")
        ws.close()

    def test_ws_auth_failure(self):
        ws = ha.HAWebSocket(self.ws_url, token="wrong")
        with self.assertRaises(ha.HAError):
            ws.connect_and_auth(attempts=1)
        ws.close()


class MqttTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.broker = _StubBroker().start()
        self.addCleanup(self.broker.stop)

    def _client(self, password="s3cret"):
        return mqtt.MqttClient(
            "127.0.0.1", self.broker.port, username="dayo",
            password=password, client_id="test-client")

    def test_connect_subscribe_publish(self):
        client = self._client()
        self.assertTrue(client.connect())
        client.subscribe("homeassistant/#")
        client.publish("home/test", "payload-1", qos=1)
        client.disconnect()
        time.sleep(0.2)
        self.assertIn("homeassistant/#",
                      self.broker.subscribed)
        self.assertIn(("home/test", b"payload-1"),
                      self.broker.published)

    def test_wrong_password_rejected(self):
        client = self._client(password="wrong")
        with self.assertRaises(mqtt.MqttAuthError):
            client.connect()
        client.close()

    def test_publish_allowlist(self):
        self.assertTrue(mqtt.check_publish_allowed(
            "home/lab/light/set", ["home/lab/#"]))
        self.assertFalse(mqtt.check_publish_allowed(
            "home2/x", ["home/lab/#"]))
        self.assertFalse(mqtt.check_publish_allowed(
            "anything", []))
        with self.assertRaises(mqtt.MqttError):
            mqtt.validate_publish_topic("home/+/set")

    def test_discovery_parse(self):
        payload = json.dumps({
            "name": "Kitchen Sensor", "manufacturer": "Acme",
            "model": "KS-1", "unique_id": "ks1",
            "state_topic": "homeassistant/sensor/ks1/state"})
        record = mqtt.parse_discovery(
            "homeassistant/sensor/ks1/config", payload)
        self.assertEqual(record["manufacturer"], "Acme")
        self.assertEqual(record["unique_id"], "ks1")
        self.assertIsNone(mqtt.parse_discovery(
            "homeassistant/sensor/ks1/state", payload))
        self.assertIsNone(mqtt.parse_discovery(
            "homeassistant/sensor/ks1/config", "not json"))

    def test_engine_connect_test(self):
        cfg = {"mqtt": {"enabled": True, "host": "127.0.0.1",
                        "port": self.broker.port,
                        "username": "dayo",
                        "subscribe_topics":
                            ["homeassistant/#"]}}
        credentials.set_secret(credentials.MQTT_PASSWORD_KEY,
                               "s3cret")
        result = engine.mqtt_connect_test(cfg)
        self.assertTrue(result["connected"], result)
        self.assertEqual(result["subscribed"],
                         ["homeassistant/#"])


class DiscoveryZigbeeMatterTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_ssdp_stub_responder(self):
        cfg = {"discovery": {"enabled": True,
                             "ssdp_timeout_s": 1}}
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]

        def responder():
            srv.settimeout(5)
            try:
                data, addr = srv.recvfrom(65536)
            except OSError:
                return
            reply = (
                "HTTP/1.1 200 OK\r\n"
                "SERVER: Linux/3.x, UPnP/1.1 (AcmeWidgets/1.0)\r\n"
                "USN: uuid:test-123::upnp:rootdevice\r\n"
                "ST: upnp:rootdevice\r\n"
                "LOCATION: http://127.0.0.1:9/desc.xml\r\n\r\n")
            srv.sendto(reply.encode(), addr)
            srv.close()

        threading.Thread(target=responder, daemon=True).start()
        records = discovery.run_ssdp(
            timeout=1, target=("127.0.0.1", port), config=cfg)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["manufacturer"],
                         "AcmeWidgets")
        self.assertEqual(records[0]["mac"], None)
        self.assertFalse(records[0]["verified"])

    def test_discovery_requires_permission(self):
        with self.assertRaises(discovery.DiscoveryError):
            discovery.run_ssdp(timeout=1)

    def test_zigbee_bridge_parse(self):
        payload = json.dumps([{
            "ieee_address": "0x00158d0001",
            "friendly_name": "kitchen_sensor",
            "model_id": "lumi.sensor",
            "definition": {"vendor": "Xiaomi",
                           "model": "WSDCGQ11LM"}}])
        records = zigbee.parse_bridge_devices(payload)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["vendor"], "Xiaomi")
        parsed = zigbee.parse_availability(
            "zigbee2mqtt/kitchen_sensor/availability",
            "offline")
        self.assertEqual(parsed, ("kitchen_sensor", False))

    def test_coordinator_hints(self):
        fake_usb = self.base / "usb"
        dev = fake_usb / "1-1"
        dev.mkdir(parents=True)
        (dev / "idVendor").write_text("0451\n")
        (dev / "idProduct").write_text("16a2\n")
        status = zigbee.coordinator_candidates(
            dev_nodes=["/dev/ttyUSB0"], usb_root=fake_usb)
        self.assertIn("0451:16a2", status["usb_hints"])
        self.assertEqual(status["serial_candidates"],
                         ["/dev/ttyUSB0"])

    def test_matter_experimental_honest(self):
        fake_net = self.base / "net"
        (fake_net / "wpan0").mkdir(parents=True)
        (fake_net / "eth0").mkdir()
        status = matter.status(net_root=fake_net)
        self.assertTrue(status["experimental"])
        self.assertEqual(status["commissioning"],
                         "NOT IMPLEMENTED")
        self.assertIn("wpan0", status["thread_interfaces"])

    def test_bluetooth_status_honest(self):
        status = bluetooth_link.status()
        self.assertIn("available", status)
        self.assertIn("detail", status)


class EngineIntentTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.url = _start_ha(self)
        credentials.set_secret(credentials.HA_TOKEN_KEY,
                               "test-token")
        self.cfg = _ha_cfg(self.url)

    def _inv(self):
        return engine.inventory(config=self.cfg)

    def test_inventory_labelled_sources(self):
        inv = self._inv()
        sources = {d["source"] for d in inv["devices"]}
        self.assertIn("home-assistant", sources)
        self.assertEqual(inv["counts_by_source"]
                         ["home-assistant"], len(STATES))

    def test_offline_intent(self):
        result = engine.handle_intent(
            "which devices are offline?", config=self.cfg,
            inv=self._inv())
        self.assertEqual(result["intent"], "list_offline")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["devices"][0]["id"],
                         "sensor.old")

    def test_turn_on_intent_executes(self):
        result = engine.handle_intent(
            "turn on the kitchen light", config=self.cfg,
            inv=self._inv())
        self.assertEqual(result["device_will_control"],
                         "light.kitchen")
        self.assertTrue(result["executed"], result)

    def test_unlock_intent_requires_confirmation(self):
        refused = engine.handle_intent(
            "unlock the front door lock", config=self.cfg,
            inv=self._inv())
        self.assertFalse(refused["executed"])
        self.assertTrue(refused.get("needs_confirmation"))
        done = engine.handle_intent(
            "unlock the front door lock", config=self.cfg,
            confirm=True, inv=self._inv())
        self.assertTrue(done["executed"], done)

    def test_scene_intent(self):
        result = engine.handle_intent(
            "activate the movie night scene",
            config=self.cfg, inv=self._inv())
        self.assertTrue(result["executed"], result)
        self.assertEqual(result["target"], "scene.movie_night")

    def test_ambiguous_turn_on_refuses(self):
        inv = {"devices": [
            {"id": "light.a", "name": "Lamp One",
             "domain": "light", "source": "home-assistant",
             "available": True},
            {"id": "light.b", "name": "Lamp Two",
             "domain": "light", "source": "home-assistant",
             "available": True}]}
        result = engine.handle_intent(
            "turn on lamp", config=self.cfg, inv=inv)
        self.assertFalse(result["executed"])
        self.assertEqual(len(result["candidates"]), 2)

    def test_favorites_persist(self):
        engine.set_favorite("light.kitchen", True)
        favs = engine.favorite_devices(self._inv())
        self.assertEqual([f["id"] for f in favs],
                         ["light.kitchen"])
        engine.set_favorite("light.kitchen", False)
        self.assertEqual(
            engine.favorite_devices(self._inv()), [])

    def test_automations_listing(self):
        listing = automations.all_listings(STATES)
        self.assertEqual(len(listing["automations"]), 1)
        self.assertEqual(len(listing["scenes"]), 1)
        self.assertIn("NOT IMPLEMENTED",
                      automations.CREATION_NOTE)

    def test_mqtt_discovery_inventory_source_label(self):
        messages = [("homeassistant/sensor/ks1/config",
                     json.dumps({"name": "KS",
                                 "unique_id": "ks1"}))]
        inv = engine.inventory(config={"homeassistant": {
            "enabled": False, "base_url": ""}},
            ha_states=[], mqtt_messages=messages)
        labels = {d["source"] for d in inv["devices"]}
        self.assertIn("mqtt-discovery", labels)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def _cli(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = ":".join(
            str(ROOT / "packages" / extra
                / "usr" / "lib" / "python3" / "dist-packages")
            for extra in ("dayoos-smarthome", "dayoos-cloud",
                          "dayoos-devices", "dayoos-ai",
                          "dayoos-maintenance"))
        return subprocess.run(
            [sys.executable,
             str(PKG / "usr" / "bin" / "dayo-home"), *args],
            capture_output=True, text=True, env=env,
            timeout=120, cwd=str(self.base))

    def test_cli_status_doctor(self):
        self.assertEqual(self._cli("--version").returncode, 0)
        proc = self._cli("status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("dayo-smarthome", proc.stdout)
        proc = self._cli("doctor")
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cli_control_lock_refusal_rc3(self):
        proc = self._cli("control", "lock", "unlock",
                         "lock.front_door")
        self.assertEqual(proc.returncode, 3, proc.stdout)

    def test_cli_mqtt_publish_refusal_rc3(self):
        proc = self._cli("mqtt", "publish", "unknown/topic",
                         "hello")
        self.assertEqual(proc.returncode, 3, proc.stdout
                         + proc.stderr)

    def test_cli_matter_experimental(self):
        proc = self._cli("matter", "status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("EXPERIMENTAL", proc.stdout)

    def test_cli_discover_refusal_without_permission(self):
        proc = self._cli("discover", "run")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
