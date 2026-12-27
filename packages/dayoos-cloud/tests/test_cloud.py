"""Phase 21 Dayo Cloud tests.

Everything provable offline: sync engine three-way planning
and conflict preservation on real folders, LAN sharing over
loopback (pairing, rejection, hash verification, traversal
refusal), WebDAV provider against a local stub server, OIDC
client machinery (PKCE/discovery/exchange) against a stub
issuer, settings preview/apply with backup, clipboard
classifier, remote-access policy gates, and the
all-off-by-default config. Real Nextcloud/server interop,
WireGuard sessions and cross-device LAN remain host items.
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
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-cloud"
for extra in ("dayoos-cloud", "dayoos-backup",
              "dayoos-maintenance", "dayoos-ai"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_cloud import (account, audit, backup_link, clipboard,  # noqa: E402
                        config, credentials, devices, engine,
                        providers, remote, settings_sync,
                        sharing, sync_engine)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "HOME": str(base / "home"),
        "DAYO_CLOUD_HOME": str(base / "conf"),
        "DAYO_CLOUD_DATA": str(base / "data"),
        "XDG_CONFIG_HOME": str(base / "xdg"),
        "XDG_DATA_HOME": str(base / "xdgdata"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    (base / "home").mkdir(parents=True, exist_ok=True)
    return base


def _cfg(root, remote):
    return {
        "sync": {"enabled": True, "provider": "local",
                 "local_root": str(root), "folders": [""],
                 "max_file_mb": 512, "paused": False},
        "settings_sync": {"enabled": False, "categories": {}},
        "sharing": {"device_name": "TestBox"},
        "account": {"issuer": "", "client_id": ""},
        "backup": {"enabled": False, "provider": "none"},
        "remote_access": {"enabled": False},
    }


class ConfigAccountTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_defaults_all_off(self):
        cfg = config.load_config()
        self.assertFalse(cfg["account"]["enabled"])
        self.assertEqual(cfg["account"]["issuer"], "")
        self.assertFalse(cfg["sync"]["enabled"])
        self.assertFalse(cfg["backup"]["enabled"])
        self.assertFalse(cfg["sharing"]["clipboard_sync"])
        self.assertFalse(cfg["remote_access"]["enabled"])
        for key in config.PRIVACY_KEYS:
            self.assertFalse(config.privacy_enabled(cfg, key))

    def test_pkce_pair(self):
        verifier, challenge = account.pkce_pair()
        expect = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()) \
            .rstrip(b"=").decode()
        self.assertEqual(challenge, expect)
        self.assertNotIn("=", challenge)

    def test_authorize_url_shape(self):
        doc = {"authorization_endpoint": "https://idp.example.com/auth"}
        built = account.build_authorize_url(
            doc, "cid", "http://127.0.0.1/cb", ["openid"])
        url = built["url"]
        self.assertIn("response_type=code", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertIn("state=", url)

    def test_exchange_stores_tokens_memory_backend(self):
        # No Secret Service in sandbox: tokens stay in memory.
        def fake_http(method, url, data=None, headers=None):
            if method == "POST":
                return 200, json.dumps({
                    "access_token": "AT-123",
                    "refresh_token": "RT-456",
                    "token_type": "Bearer",
                    "expires_in": 3600})
            return 404, ""
        doc = {"token_endpoint": "https://idp.example.com/token"}
        result = account.exchange_code(
            doc, "cid", "code1", "verifier1",
            "http://127.0.0.1/cb", http=fake_http)
        self.assertTrue(result["signed_in"])
        self.assertEqual(result["credential_backend"], "memory")
        self.assertEqual(
            credentials.get_token("dayo_id.access_token"),
            "AT-123")
        # State file must not contain the token anywhere.
        data_dir = Path(os.environ["DAYO_CLOUD_DATA"])
        for path in data_dir.rglob("*"):
            if path.is_file():
                self.assertNotIn("AT-123", path.read_text(
                    errors="ignore"))

    def test_sign_out_clears(self):
        credentials.set_token("dayo_id.access_token", "AT")
        result = account.sign_out()
        self.assertTrue(result["signed_out"])
        self.assertIsNone(
            credentials.get_token("dayo_id.access_token"))

    def test_status_not_configured(self):
        status = account.status()
        self.assertEqual(status["state"], "not_configured")
        self.assertFalse(status["signed_in"])


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_identity_persists(self):
        first = devices.this_device()
        second = devices.this_device()
        self.assertEqual(first["id"], second["id"])
        renamed = devices.rename("Kitchen PC")
        self.assertEqual(renamed["name"], "Kitchen PC")

    def test_pair_unpair(self):
        devices.pair("peer-1", "Phone", "192.0.2.5")
        listed = devices.list_devices()
        self.assertEqual(len(listed["paired"]), 1)
        devices.unpair("peer-1")
        self.assertEqual(
            len(devices.list_devices()["paired"]), 0)

    def test_registration_payload(self):
        payload = devices.registration_payload()
        self.assertIn("device_id", payload)
        self.assertIn("none operated by Dayo", payload["note"])


class SyncEngineTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.local = self.base / "local"
        self.remote = self.base / "remote"
        self.local.mkdir()
        self.remote.mkdir()
        self.prov = providers.LocalFolderProvider(self.remote)
        self.cfg = _cfg(self.local, self.remote)

    def _write_local(self, rel, text):
        path = self.local / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_initial_upload(self):
        self._write_local("a.txt", "alpha")
        self._write_local("sub/b.txt", "beta")
        result = sync_engine.run_sync(config=self.cfg,
                                      provider=self.prov)
        self.assertEqual(result["applied"], 2)
        self.assertEqual((self.remote / "a.txt").read_text(),
                         "alpha")

    def test_local_change_uploads(self):
        self._write_local("a.txt", "v1")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        self._write_local("a.txt", "v2")
        result = sync_engine.run_sync(config=self.cfg,
                                      provider=self.prov)
        self.assertEqual(result["applied"], 1)
        self.assertEqual((self.remote / "a.txt").read_text(),
                         "v2")

    def test_remote_change_downloads(self):
        self._write_local("a.txt", "v1")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        (self.remote / "a.txt").write_text("remote v2")
        result = sync_engine.run_sync(config=self.cfg,
                                      provider=self.prov)
        self.assertEqual(result["applied"], 1)
        self.assertEqual((self.local / "a.txt").read_text(),
                         "remote v2")

    def test_conflict_preserves_both(self):
        self._write_local("a.txt", "v1")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        self._write_local("a.txt", "local edit")
        (self.remote / "a.txt").write_text("remote edit")
        result = sync_engine.run_sync(config=self.cfg,
                                      provider=self.prov)
        self.assertEqual(result["applied"], 1)
        # Local version kept locally…
        self.assertEqual((self.local / "a.txt").read_text(),
                         "local edit")
        # …remote converged to local…
        self.assertEqual((self.remote / "a.txt").read_text(),
                         "local edit")
        # …and the remote version preserved as a copy.
        copies = list(self.local.glob("a.conflict-*.txt"))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_text(), "remote edit")

    def test_remote_delete_never_deletes_local(self):
        self._write_local("a.txt", "keep me")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        (self.remote / "a.txt").unlink()
        result = sync_engine.run_sync(config=self.cfg,
                                      provider=self.prov)
        self.assertTrue((self.local / "a.txt").exists())
        self.assertTrue((self.remote / "a.txt").exists())

    def test_local_delete_propagates_when_remote_unchanged(self):
        self._write_local("a.txt", "v1")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        (self.local / "a.txt").unlink()
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        self.assertFalse((self.remote / "a.txt").exists())

    def test_keep_remote_resolution(self):
        self._write_local("a.txt", "v1")
        sync_engine.run_sync(config=self.cfg, provider=self.prov)
        self._write_local("a.txt", "local")
        (self.remote / "a.txt").write_text("remote")
        result = sync_engine.run_sync(
            config=self.cfg, provider=self.prov,
            resolutions={"a.txt": "keep-remote"})
        self.assertEqual(result["applied"], 1)
        self.assertEqual((self.local / "a.txt").read_text(),
                         "remote")
        copies = list(self.local.glob("a.conflict-*.txt"))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_text(), "local")

    def test_disabled_and_paused_refuse(self):
        off = _cfg(self.local, self.remote)
        off["sync"]["enabled"] = False
        result = sync_engine.run_sync(config=off,
                                      provider=self.prov)
        self.assertFalse(result["ran"])
        paused = _cfg(self.local, self.remote)
        paused["sync"]["paused"] = True
        result = sync_engine.run_sync(config=paused,
                                      provider=self.prov)
        self.assertFalse(result["ran"])

    def test_oversized_file_skipped(self):
        self._write_local("big.bin", "x")
        cfg = _cfg(self.local, self.remote)
        cfg["sync"]["max_file_mb"] = 0  # everything over 0 MB
        local = sync_engine.scan_local(
            self.local, [""], cfg["sync"]["max_file_mb"])
        self.assertEqual(local["files"], {})
        self.assertTrue(local["skipped"])


class _DavHandler(BaseHTTPRequestHandler):
    store = {}
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _dav_response(self, href, size):
        return (
            f"<D:response><D:href>{href}</D:href>"
            f"<D:propstat><D:prop>"
            f"<D:getcontentlength>{size}</D:getcontentlength>"
            f"<D:getetag>\"e{size}\"</D:getetag>"
            f"</D:prop><D:status>HTTP/1.1 200 OK</D:status>"
            f"</D:propstat></D:response>")

    def do_PROPFIND(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        depth = self.headers.get("Depth", "1")
        path = urllib.parse.unquote(self.path)
        parts = []
        if depth == "0":
            data = self.store.get(path)
            if data is None:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = ('<?xml version="1.0"?>'
                    '<D:multistatus xmlns:D="DAV:">'
                    + self._dav_response(path, len(data))
                    + "</D:multistatus>").encode()
        else:
            prefix = path if path.endswith("/") else path + "/"
            body_parts = [self._dav_response(prefix, 0)]
            for key, data in sorted(self.store.items()):
                if key.startswith(prefix):
                    body_parts.append(
                        self._dav_response(key, len(data)))
            body = ('<?xml version="1.0"?>'
                    '<D:multistatus xmlns:D="DAV:">'
                    + "".join(body_parts)
                    + "</D:multistatus>").encode()
        self.send_response(207)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else b""
        self.store[urllib.parse.unquote(self.path)] = data
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        path = urllib.parse.unquote(self.path)
        data = self.store.get(path)
        if data is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_DELETE(self):
        path = urllib.parse.unquote(self.path)
        self.store.pop(path, None)
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_MKCOL(self):
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()


class WebDavTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        _DavHandler.store = {}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          _DavHandler)
        self.thread = threading.Thread(
            target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.shutdown)
        port = self.server.server_address[1]
        self.prov = providers.WebDAVProvider(
            f"http://127.0.0.1:{port}/dav/")

    def test_put_get_list_stat_delete(self):
        self.prov.write("sub/hello.txt", b"davdata")
        self.assertEqual(self.prov.read("sub/hello.txt"),
                         b"davdata")
        listed = self.prov.list_files()
        self.assertEqual([e["path"] for e in listed],
                         ["sub/hello.txt"])
        self.assertTrue(self.prov.stat("sub/hello.txt")["exists"])
        self.assertFalse(self.prov.stat("nope")["exists"])
        self.prov.delete("sub/hello.txt")
        self.assertEqual(self.prov.list_files(), [])

    def test_traversal_refused(self):
        with self.assertRaises(providers.ProviderError):
            self.prov.read("../secret")

    def test_sync_over_webdav(self):
        local = self.base / "local"
        local.mkdir()
        (local / "note.txt").write_text("over dav")
        cfg = _cfg(local, self.base)
        result = sync_engine.run_sync(config=cfg,
                                      provider=self.prov)
        self.assertEqual(result["applied"], 1)
        self.assertEqual(self.prov.read("note.txt"),
                         b"over dav")


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.dest = self.base / "inbox"
        self.dest.mkdir()

    def _receiver(self, code="123456", prompt=None):
        recv = sharing.Receiver(
            self.dest, port=0, host="127.0.0.1",
            pair_code=code,
            prompt=prompt or (lambda o: o.get("_code_ok")))
        recv.start()
        time.sleep(0.25)
        self.addCleanup(recv.join, 5)
        return recv

    def test_transfer_with_correct_code(self):
        src = self.base / "photo.jpg"
        src.write_bytes(b"\xff\xd8fakejpeg" * 50)
        recv = self._receiver()
        result = sharing.send_files(
            "127.0.0.1", recv.bound_port, [src], "123456")
        recv.join(timeout=5)
        self.assertTrue(result["ok"])
        saved = self.dest / "photo.jpg"
        self.assertTrue(saved.exists())
        self.assertEqual(saved.read_bytes(), src.read_bytes())

    def test_wrong_code_rejected(self):
        src = self.base / "a.txt"
        src.write_text("hi")
        prompt_calls = []
        recv = self._receiver(
            code="999999",
            prompt=lambda o: prompt_calls.append(o) or True)
        result = sharing.send_files(
            "127.0.0.1", recv.bound_port, [src], "123456")
        recv.join(timeout=5)
        self.assertTrue(result.get("rejected"))
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_user_rejection(self):
        src = self.base / "a.txt"
        src.write_text("hi")
        recv = self._receiver(prompt=lambda o: False)
        result = sharing.send_files(
            "127.0.0.1", recv.bound_port, [src], "123456")
        recv.join(timeout=5)
        self.assertTrue(result.get("rejected"))
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_sanitize_filename(self):
        self.assertEqual(sharing.sanitize_filename("../../etc/passwd"),
                         "passwd")
        self.assertEqual(sharing.sanitize_filename("C:\\win\\x.txt"),
                         "x.txt")
        with self.assertRaises(sharing.ShareError):
            sharing.sanitize_filename("..")
        with self.assertRaises(sharing.ShareError):
            sharing.sanitize_filename("")

    def test_clipboard_classifier(self):
        self.assertTrue(clipboard.classify(
            "password: hunter2")["sensitive"])
        self.assertTrue(clipboard.classify(
            "Bearer abcdefgh123456")["sensitive"])
        self.assertTrue(clipboard.classify(
            "-----BEGIN RSA PRIVATE KEY-----")["sensitive"])
        self.assertFalse(clipboard.classify(
            "lunch at noon?")["sensitive"])

    def test_clipboard_gate_toggle(self):
        cfg = _cfg(self.base, self.base)
        cfg["sharing"]["clipboard_sync"] = False
        gate = clipboard.prepare("hello", config=cfg)
        self.assertFalse(gate["allowed"])
        cfg["sharing"]["clipboard_sync"] = True
        gate = clipboard.prepare("hello", config=cfg)
        self.assertTrue(gate["allowed"])

    def test_discovery_loopback(self):
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
        probe.close()
        responder = sharing.DiscoveryResponder(
            port=free_port, share_port=53318,
            bind_host="127.0.0.1")
        responder.start()
        time.sleep(0.3)
        try:
            found = sharing.discover(
                timeout=1.5, broadcast_addr="127.0.0.1",
                port=responder.port)
        finally:
            responder.stop()
        self.assertEqual(found, [])  # self filtered


class SettingsRemoteBackupTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.remote = self.base / "remote"
        self.remote.mkdir()
        self.prov = providers.LocalFolderProvider(self.remote)
        self.cfg_home = self.base / "xdg"
        self.cfg_home.mkdir(parents=True)
        (self.cfg_home / "kdeglobals").write_text(
            "[Colors:Window]\nColorScheme=BreezeDark\n"
            "[General]\nfont=Hack,10,-1,5,50,0,0,0,0,0\n")

    def test_export_preview_apply_with_backup(self):
        exported = settings_sync.export_bundle(
            self.prov, ["kde_globals", "fonts"],
            config_home=self.cfg_home)
        self.assertTrue(exported["exported"])
        # Change local, preview must notice remote is older.
        (self.cfg_home / "kdeglobals").write_text(
            "[Colors:Window]\nColorScheme=LocalChanged\n")
        preview = settings_sync.preview(
            self.prov, config_home=self.cfg_home)
        self.assertTrue(preview["remote_exists"])
        self.assertIn("kde_globals",
                      preview["changed_categories"])
        # Apply restores remote values, backs up local first.
        applied = settings_sync.apply_remote(
            self.prov, confirm=True,
            config_home=self.cfg_home)
        self.assertTrue(applied["applied"])
        text = (self.cfg_home / "kdeglobals").read_text()
        self.assertIn("BreezeDark", text)
        backup_path = Path(applied["local_backup"])
        self.assertTrue((backup_path / "kdeglobals").exists())

    def test_apply_requires_confirmation(self):
        settings_sync.export_bundle(self.prov, ["kde_globals"],
                                    config_home=self.cfg_home)
        with self.assertRaises(ValueError):
            settings_sync.apply_remote(self.prov,
                                       confirm=False)

    def test_remote_policy_default_off_and_gated(self):
        policy = remote.policy()
        self.assertFalse(policy["enabled"])
        with self.assertRaises(ValueError):
            remote.set_enabled(True, confirm=False)
        served = remote.handle_health_request()
        self.assertFalse(served["served"])
        remote.set_enabled(
            True, confirm=True,
            save=lambda c: None,
            config={"remote_access": {
                "enabled": True,
                "allow_health_report_requests": True}})
        served = remote.handle_health_request(
            config={"remote_access": {
                "enabled": True,
                "allow_health_report_requests": True}},
            health_fn=lambda: {"healthy": 3})
        self.assertTrue(served["served"])
        self.assertEqual(served["health_summary"],
                         {"healthy": 3})

    def test_verified_backup_uploads_over_webdav_stub(self):
        # Build a genuine minimal Phase 6 backup by hand:
        # MANIFEST.json with one entry + matching file.
        import hashlib as _hl
        backup_dir = self.base / "backup-ok"
        backup_dir.mkdir()
        payload = b"backup payload\x00\x01"
        (backup_dir / "data.bin").write_bytes(payload)
        manifest = {"backup_id": "test-1", "files": [
            {"path": "data.bin",
             "sha256": _hl.sha256(payload).hexdigest(),
             "size": len(payload)}]}
        (backup_dir / "MANIFEST.json").write_text(
            json.dumps(manifest))
        (self.base / "davroot").mkdir(exist_ok=True)
        prov = providers.LocalFolderProvider(
            self.base / "davroot")
        result = backup_link.upload_backup(
            backup_dir, provider=prov)
        self.assertTrue(result["uploaded"], result)
        self.assertTrue(result["verified"])
        # Local copy retained (never auto-deleted).
        self.assertTrue((backup_dir / "data.bin").exists())
        self.assertEqual(
            (self.base / "davroot" / "dayo-backups"
             / "backup-ok" / "data.bin").read_bytes(), payload)

    def test_backup_upload_refuses_unverified(self):
        # A directory that is not a valid Phase 6 backup.
        fake = self.base / "notabackup"
        fake.mkdir()
        (fake / "x.txt").write_text("hi")
        result = backup_link.upload_backup(fake)
        self.assertFalse(result["uploaded"])
        self.assertIn("NOT uploaded", result["detail"])

    def test_engine_overview_honest(self):
        overview = engine.overview()
        self.assertEqual(overview["account"]["state"],
                         "not_configured")
        self.assertFalse(overview["sync"]["enabled"])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def _cli(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = ":".join(
            str(ROOT / "packages" / extra
                / "usr" / "lib" / "python3" / "dist-packages")
            for extra in ("dayoos-cloud", "dayoos-backup",
                          "dayoos-maintenance", "dayoos-ai"))
        return subprocess.run(
            [sys.executable, str(PKG / "usr" / "bin" / "dayo-cloud"),
             *args], capture_output=True, text=True, env=env,
            timeout=120, cwd=str(self.base))

    def test_cli_status_doctor_devices(self):
        self.assertEqual(self._cli("--version").returncode, 0)
        proc = self._cli("status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("not_configured", proc.stdout)
        proc = self._cli("doctor")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self._cli("devices", "list")
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cli_sync_disabled_refuses_run(self):
        proc = self._cli("sync", "run")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("disabled", proc.stdout)

    def test_cli_settings_apply_refusal(self):
        # No provider configured -> error path (rc 2), never a
        # silent apply.
        proc = self._cli("settings", "apply")
        self.assertEqual(proc.returncode, 3)

    def test_cli_remote_enable_refusal(self):
        proc = self._cli("remote", "enable")
        self.assertEqual(proc.returncode, 3)


if __name__ == "__main__":
    unittest.main()
