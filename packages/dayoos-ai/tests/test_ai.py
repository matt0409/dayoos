"""Phase 17 Dayo AI engine tests.

Everything external is faked: provider HTTP servers run on
loopback stub servers, voice/model binaries are stub scripts on
a fake PATH, credential/conversation stores live in temp dirs.
No real network, API keys, microphones or model downloads are
involved — what is proven is request shaping, privacy gates,
storage, rendering safety and honest unavailable reporting.
Live model/voice/desktop behaviour remains a host item.
"""

import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-ai"
for extra in ("dayoos-ai", "dayoos-devices", "dayoos-updates",
              "dayoos-performance"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_ai import actions, config, credentials, engine, knowledge  # noqa: E402
from dayo_ai import models, providers, render, voice  # noqa: E402
from dayo_ai.conversations import ConversationStore  # noqa: E402


def _env_home(case):
    """Point Dayo AI config/data at a temp dir for one test."""
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "DAYO_AI_HOME": str(base / "cfg"),
        "DAYO_AI_DATA": str(base / "data"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    return base


# ------------------------------------------------------------------ #
class ConfigTests(unittest.TestCase):
    def test_defaults_are_privacy_first(self):
        cfg = config.default_config()
        self.assertFalse(cfg["cloud_enabled"])
        self.assertFalse(cfg["voice"]["enabled"])
        self.assertFalse(cfg["voice"]["wake_word"])
        self.assertTrue(cfg["providers"]["ollama"]["enabled"])
        self.assertFalse(cfg["providers"]["openai"]["enabled"])
        self.assertFalse(cfg["providers"]["gemini"]["enabled"])
        self.assertEqual(cfg["default_provider"], "ollama")

    def test_roundtrip_preserves_unknown_keys(self):
        _env_home(self)
        cfg = config.load_config()
        cfg["custom"] = {"nested": 1}
        cfg["default_provider"] = "llama_cpp"
        config.save_config(cfg)
        loaded = config.load_config()
        self.assertEqual(loaded["custom"], {"nested": 1})
        self.assertEqual(loaded["default_provider"], "llama_cpp")

    def test_corrupt_config_falls_back_to_defaults(self):
        base = _env_home(self)
        path = config.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{nope")
        self.assertEqual(config.load_config()["default_provider"],
                         "ollama")


class CredentialTests(unittest.TestCase):
    def _store(self):
        base = _env_home(self)
        return credentials.CredentialStore(
            path=base / "cfg" / "credentials.json", backend="file")

    def test_file_backend_roundtrip_and_modes(self):
        store = self._store()
        self.assertEqual(store.backend, "file")
        self.assertFalse(store.has("openai"))
        store.set("openai", "sk-test-value")
        self.assertTrue(store.has("openai"))
        self.assertEqual(store.get("openai"), "sk-test-value")
        path = store._path
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(
            stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        self.assertTrue(store.delete("openai"))
        self.assertIsNone(store.get("openai"))

    def test_key_never_in_repr(self):
        store = self._store()
        store.set("openai", "sk-secret-xyz")
        self.assertNotIn("sk-secret-xyz", repr(store))

    def test_empty_key_rejected(self):
        store = self._store()
        with self.assertRaises(ValueError):
            store.set("openai", "  ")


# ------------------------------------------------------------------ #
class _Capture:
    def __init__(self):
        self.requests = []          # (method, path, headers, body)


def _start_server(responses):
    """responses: dict path-prefix -> (status, body_str_or_callable)."""
    capture = _Capture()

    class Handler(BaseHTTPRequestHandler):
        def _handle(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            capture.requests.append(
                (method, self.path, dict(self.headers), body))
            for prefix, spec in responses.items():
                if self.path.startswith(prefix):
                    status, payload = spec(method, self.path, body,
                                           self.headers) \
                        if callable(spec) else spec
                    if isinstance(payload, list):  # streamed chunks
                        self.send_response(status)
                        self.send_header("Content-Type",
                                         "application/x-ndjson")
                        self.end_headers()
                        for chunk in payload:
                            self.wfile.write(chunk.encode())
                        return
                    data = payload.encode()
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"error":"not found"}')

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, capture


class ProviderHttpTests(unittest.TestCase):
    def _server(self, responses):
        server, capture = _start_server(responses)
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return f"http://127.0.0.1:{server.server_address[1]}", capture

    def test_ollama_status_chat_and_stream(self):
        def chat(method, path, body, headers):
            payload = json.loads(body)
            if payload.get("stream"):
                return 200, ['{"message":{"content":"Hel"}}\n',
                             '{"message":{"content":"lo"}}\n',
                             '{"message":{"content":""},"done":true}\n']
            return 200, json.dumps(
                {"message": {"content": "Hello"}})
        base, capture = self._server({
            "/api/tags": (200, json.dumps(
                {"models": [{"name": "llama3.2:1b"}]})),
            "/api/chat": chat,
        })
        provider = providers.OllamaProvider({"base_url": base,
                                             "enabled": True})
        status = provider.status()
        self.assertTrue(status.available)
        self.assertEqual(status.models, ["llama3.2:1b"])
        msgs = [{"role": "user", "content": "hi"}]
        self.assertEqual(provider.chat(msgs, "llama3.2:1b"), "Hello")
        tokens = []
        out = provider.chat(msgs, "llama3.2:1b", on_token=tokens.append)
        self.assertEqual(out, "Hello")
        self.assertEqual(tokens, ["Hel", "lo"])

    def test_ollama_unavailable_honest(self):
        # Reserve then release a port so connections are refused.
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        provider = providers.OllamaProvider(
            {"base_url": f"http://127.0.0.1:{port}", "enabled": True})
        status = provider.status()
        self.assertFalse(status.available)
        self.assertIn("cannot reach", status.detail)
        with self.assertRaises(providers.ProviderUnavailable):
            provider.list_models()

    def test_openai_requires_key_and_sends_header_not_url(self):
        base, capture = self._server({
            "/v1/models": (200, json.dumps(
                {"data": [{"id": "gpt-4o-mini"}]})),
            "/v1/chat/completions": (200, json.dumps({"choices": [
                {"message": {"content": "hey"}}]})),
        })
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = credentials.CredentialStore(
            path=Path(tmp.name) / "creds.json", backend="file")
        provider = providers.OpenAICompatProvider(
            "openai", "OpenAI", {"base_url": base + "/v1",
                                 "enabled": True}, store)
        self.assertFalse(provider.status().available)
        self.assertIn("no API key", provider.status().detail)
        store.set("openai", "sk-live-test")
        status = provider.status()
        self.assertTrue(status.available)
        self.assertEqual(status.models, ["gpt-4o-mini"])
        reply = provider.chat([{"role": "user", "content": "x"}],
                              "gpt-4o-mini")
        self.assertEqual(reply, "hey")
        _method, path, headers, _body = capture.requests[-1]
        self.assertNotIn("sk-live-test", path)
        self.assertEqual(headers.get("Authorization"),
                         "Bearer sk-live-test")

    def test_openai_sse_stream_and_error_without_key_leak(self):
        def chat(method, path, body, headers):
            if headers.get("Authorization") != "Bearer good":
                return 401, json.dumps({"error": {"message": "bad key"}})
            return 200, ['data: {"choices":[{"delta":{"content":"A"}}]}\n',
                         'data: {"choices":[{"delta":{"content":"B"}}]}\n',
                         'data: [DONE]\n']
        base, _capture = self._server({"/v1/chat/completions": chat})
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = credentials.CredentialStore(
            path=Path(tmp.name) / "creds.json", backend="file")
        store.set("openai", "bad")
        provider = providers.OpenAICompatProvider(
            "openai", "OpenAI", {"base_url": base + "/v1",
                                 "enabled": True}, store)
        with self.assertRaises(providers.ProviderError) as ctx:
            provider.chat([{"role": "user", "content": "x"}], "m")
        self.assertNotIn("bad", str(ctx.exception).replace("bad key", ""))
        store.set("openai", "good")
        tokens = []
        out = provider.chat([{"role": "user", "content": "x"}], "m",
                            on_token=tokens.append)
        self.assertEqual(out, "AB")

    def test_gemini_key_in_header_and_payload_shape(self):
        seen = {}

        def gen(method, path, body, headers):
            seen["path"] = path
            seen["headers"] = headers
            seen["body"] = json.loads(body)
            return 200, json.dumps({"candidates": [{"content": {
                "parts": [{"text": "gem reply"}]}}]})
        base, _c = self._server({
            "/v1beta/models": gen,
            "/v1beta/models/gemini-2.0-flash:generateContent": gen,
        })
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = credentials.CredentialStore(
            path=Path(tmp.name) / "creds.json", backend="file")
        store.set("gemini", "AIza-test")
        provider = providers.GeminiProvider(
            {"base_url": base + "/v1beta", "enabled": True}, store)
        reply = provider.chat(
            [{"role": "system", "content": "be brief"},
             {"role": "user", "content": "hi"}], "gemini-2.0-flash")
        self.assertEqual(reply, "gem reply")
        self.assertNotIn("AIza-test", seen["path"])
        self.assertEqual(seen["headers"].get("x-goog-api-key"),
                         "AIza-test")
        self.assertEqual(seen["body"]["systemInstruction"]
                         ["parts"][0]["text"], "be brief")
        self.assertEqual(seen["body"]["contents"][0]["role"], "user")

    def test_anthropic_headers_and_system_split(self):
        seen = {}

        def messages(method, path, body, headers):
            seen["headers"] = headers
            seen["body"] = json.loads(body)
            return 200, json.dumps({"content": [
                {"type": "text", "text": "claude says"}]})
        base, _c = self._server({"/v1/messages": messages})
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = credentials.CredentialStore(
            path=Path(tmp.name) / "creds.json", backend="file")
        store.set("anthropic", "sk-ant-test")
        provider = providers.AnthropicProvider(
            {"base_url": base + "/v1", "enabled": True}, store)
        reply = provider.chat(
            [{"role": "system", "content": "sys"},
             {"role": "user", "content": "hi"}], "claude-3-5-haiku-latest")
        self.assertEqual(reply, "claude says")
        self.assertEqual(seen["headers"].get("x-api-key"), "sk-ant-test")
        self.assertEqual(seen["headers"].get("anthropic-version"),
                         "2023-06-01")
        self.assertEqual(seen["body"]["system"], "sys")
        self.assertEqual(seen["body"]["messages"][0]["role"], "user")

    def test_llama_cpp_models_endpoint(self):
        base, _c = self._server({
            "/v1/models": (200, json.dumps(
                {"data": [{"id": "local-model"}]})),
            "/v1/chat/completions": (200, json.dumps({"choices": [
                {"message": {"content": "llama!"}}]})),
        })
        provider = providers.LlamaCppProvider(
            {"base_url": base, "enabled": True})
        self.assertEqual(provider.list_models(), ["local-model"])
        self.assertEqual(
            provider.chat([{"role": "user", "content": "x"}],
                          "local-model"), "llama!")


# ------------------------------------------------------------------ #
class FakeProvider(providers.BaseProvider):
    def __init__(self, pid="fake", kind="local", reply="fake reply",
                 cfg=None):
        super().__init__(cfg if cfg is not None
                         else {"enabled": True, "default_model": "m1"})
        self.id = pid
        self.name = f"Fake {pid}"
        self.kind = kind
        self._reply = reply
        self.calls = []
        self.images_seen = None

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        self.calls.append((list(messages), model))
        self.images_seen = images
        if on_token:
            on_token(self._reply)
        return self._reply

    def list_models(self):
        return ["m1"]


class EngineTests(unittest.TestCase):
    def _assistant(self, fake, cfg_extra=None):
        _env_home(self)
        cfg = config.default_config()
        if cfg_extra:
            cfg.update(cfg_extra)
        store = credentials.CredentialStore(backend="file")
        return engine.Assistant(
            config=cfg, credentials=store,
            store=ConversationStore(),
            providers={fake.id: fake})

    def test_guide_answers_without_provider(self):
        fake = FakeProvider()
        assistant = self._assistant(fake)
        result = assistant.ask("How do I change my wallpaper?")
        self.assertEqual(result["source_kind"], "guide")
        self.assertIn("Wallpaper", result["reply"])
        self.assertEqual(fake.calls, [])
        conv = assistant.store.load(result["conversation_id"])
        self.assertEqual(conv["messages"][-1]["source_kind"], "guide")

    def test_explicit_provider_bypasses_guide(self):
        fake = FakeProvider()
        assistant = self._assistant(fake)
        result = assistant.ask("How do I change my wallpaper?",
                               provider_id="fake")
        self.assertEqual(result["source_kind"], "local")
        self.assertEqual(len(fake.calls), 1)

    def test_cloud_disabled_gate(self):
        fake = FakeProvider(pid="openai", kind="cloud")
        assistant = self._assistant(fake)
        with self.assertRaises(engine.AssistantError) as ctx:
            assistant.ask("hello", provider_id="openai")
        self.assertIn("Cloud providers are disabled",
                      str(ctx.exception))

    def test_cloud_attachment_needs_consent(self):
        fake = FakeProvider(pid="openai", kind="cloud")
        assistant = self._assistant(fake, {"cloud_enabled": True})
        base = _env_home(self)
        note = base / "note.txt"
        note.write_text("secret plans\n")
        with self.assertRaises(engine.NeedsCloudConsent) as ctx:
            assistant.ask("summarize", provider_id="openai",
                          attachments=[str(note)])
        self.assertIn("note.txt", str(ctx.exception))
        result = assistant.ask("summarize this", provider_id="openai",
                               attachments=[str(note)],
                               allow_cloud_upload=True)
        self.assertEqual(result["source_kind"], "cloud")
        sent = fake.calls[-1][0][-1]["content"]
        self.assertIn("<attachment", sent)
        self.assertIn("secret plans", sent)
        system = fake.calls[-1][0][0]["content"]
        self.assertIn("UNTRUSTED", system)

    def test_attachment_binary_and_image_notes(self):
        fake = FakeProvider()
        assistant = self._assistant(fake)
        base = _env_home(self)
        blob = base / "archive.zip"
        blob.write_bytes(b"PK\x03\x04binary")
        assistant.ask("what is this?", provider_id="fake",
                      attachments=[str(blob)])
        sent = fake.calls[-1][0][-1]["content"]
        self.assertIn("binary file", sent)
        self.assertNotIn("PK", sent.split("binary file")[0][-30:])
        img = base / "pic.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        assistant.ask("describe", provider_id="fake",
                      attachments=[str(img)])
        sent = fake.calls[-1][0][-1]["content"]
        self.assertIn("not sent", sent)  # fake model has no vision hint
        self.assertIsNone(fake.images_seen)

    def test_vision_model_receives_images(self):
        fake = FakeProvider(reply="a cat")
        assistant = self._assistant(fake)
        base = _env_home(self)
        img = base / "cat.png"
        img.write_bytes(b"\x89PNG data")
        assistant.ask("what is this?", provider_id="fake",
                      model="llava:7b", attachments=[str(img)])
        self.assertTrue(fake.images_seen)
        self.assertIsInstance(fake.images_seen[0], str)

    def test_regenerate_and_edit(self):
        fake = FakeProvider(reply="answer one")
        assistant = self._assistant(fake)
        result = assistant.ask("question?", provider_id="fake")
        fake._reply = "answer two"
        regen = assistant.regenerate(result["conversation_id"])
        self.assertEqual(regen["reply"], "answer two")
        conv = assistant.store.load(result["conversation_id"])
        replies = [m["content"] for m in conv["messages"]
                   if m["role"] == "assistant"]
        self.assertEqual(replies, ["answer two"])
        edited = assistant.edit_and_resend(
            result["conversation_id"], 0, "edited question?")
        self.assertEqual(edited["reply"], "answer two")
        conv = assistant.store.load(result["conversation_id"])
        self.assertEqual(conv["messages"][0]["content"],
                         "edited question?")
        self.assertEqual(len(conv["messages"]), 2)

    def test_status_report_has_no_key_values(self):
        fake = FakeProvider()
        assistant = self._assistant(fake)
        assistant.credentials.set("openai", "sk-do-not-leak")
        report = assistant.status_report()
        self.assertNotIn("sk-do-not-leak", json.dumps(report))
        self.assertEqual(report["credential_backend"], "file")


class ConversationStoreTests(unittest.TestCase):
    def test_crud_search_export(self):
        _env_home(self)
        store = ConversationStore()
        conv = store.create()
        store.append(conv, "user", "Where is the backup stored?")
        store.append(conv, "assistant", "In ~/.local/share",
                     provider="ollama", model="m1",
                     source_kind="local")
        store.save(conv)
        loaded = store.load(conv["id"])
        self.assertEqual(loaded["title"],
                         "Where is the backup stored?")
        self.assertEqual(len(store.list_summaries()), 1)
        hits = store.search("backup stored")
        self.assertEqual(len(hits), 1)
        self.assertIn("backup", hits[0]["snippet"].lower())
        md = store.export_markdown(loaded)
        self.assertIn("## You", md)
        self.assertIn("ollama", md)
        self.assertTrue(store.delete(conv["id"]))
        self.assertEqual(store.list_summaries(), [])

    def test_invalid_id_rejected(self):
        _env_home(self)
        store = ConversationStore()
        with self.assertRaises(ValueError):
            store.load("../../etc/passwd")

    def test_retention_last_n(self):
        _env_home(self)
        store = ConversationStore()
        ids = []
        for i in range(3):
            conv = store.create()
            store.append(conv, "user", f"q{i}")
            store.save(conv)
            ids.append(conv["id"])
        deleted = store.apply_retention("last_n", 2, 0)
        self.assertEqual(deleted, 1)
        self.assertEqual(len(store.list_summaries()), 2)


# ------------------------------------------------------------------ #
class ActionTests(unittest.TestCase):
    def test_catalog_shape(self):
        rows = actions.available_actions()
        ids = {r["id"] for r in rows}
        self.assertIn("open_app_center", ids)
        self.assertIn("check_storage", ids)
        self.assertIn("system_diagnostic", ids)
        for row in rows:
            self.assertIn(row["kind"], ("open", "info"))
            self.assertIsInstance(row["available"], bool)

    def test_unknown_action_rejected_and_audited(self):
        _env_home(self)
        with self.assertRaises(actions.ActionError):
            actions.perform("rm_rf_everything")
        lines = actions.read_audit()
        self.assertTrue(any("rejected" in l for l in lines))

    def test_open_requires_confirmation(self):
        _env_home(self)
        launched = []
        with mock.patch.object(actions.shutil, "which",
                               return_value="/usr/bin/dayo-app-center"):
            result = actions.perform("open_app_center",
                                     confirmed=False,
                                     launcher=launched.append)
        self.assertTrue(result["needs_confirmation"])
        self.assertEqual(launched, [])
        with mock.patch.object(actions.shutil, "which",
                               return_value="/usr/bin/dayo-app-center"):
            result = actions.perform("open_app_center", confirmed=True,
                                     launcher=launched.append)
        self.assertTrue(result["executed"])
        self.assertEqual(launched, [["/usr/bin/dayo-app-center"]])

    def test_open_unavailable_binary(self):
        _env_home(self)
        with mock.patch.object(actions.shutil, "which",
                               return_value=None):
            with self.assertRaises(actions.ActionError):
                actions.perform("open_app_center", confirmed=True)

    def test_info_actions_return_real_shapes(self):
        _env_home(self)
        result = actions.perform("list_applications")
        self.assertTrue(result["executed"])
        self.assertIn("applications", result["result"])
        result = actions.perform("check_storage")
        self.assertIn("storage", result["result"])


class ModelsTests(unittest.TestCase):
    def test_catalog_sane(self):
        ids = [e["id"] for e in models.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in models.CATALOG:
            self.assertGreater(entry["size_gb"], 0)
            self.assertGreater(entry["ram_gb"], 0)

    def test_model_id_validation_blocks_injection(self):
        for bad in ("-rf", "--help", "a b", "a;rm -rf /", "", "x|y",
                    "ünïcode"):
            with self.assertRaises(ValueError, msg=bad):
                models.validate_model_id(bad)
        for good in ("llama3.2:1b", "qwen2.5:7b", "phi3:mini",
                     "gemma3:4b"):
            self.assertEqual(models.validate_model_id(good), good)

    def test_recommendations_by_ram(self):
        small = {r["id"]: r for r in
                 models.recommend({"total_ram_gb": 4.0})}
        self.assertEqual(small["llama3.2:1b"]["verdict"], "comfortable")
        self.assertEqual(small["qwen2.5:32b"]["verdict"],
                         "not_enough_ram")
        unknown = models.recommend({"total_ram_gb": None})
        self.assertTrue(all(r["verdict"] == "unknown" for r in unknown))

    def test_ollama_argv_and_list_parsing(self):
        self.assertEqual(models.ollama_pull_argv("llama3.2:1b"),
                         ["ollama", "pull", "llama3.2:1b"])

        class Proc:
            returncode = 0
            stdout = ("NAME          SIZE\n"
                      "llama3.2:1b   1.3 GB\nqwen2.5:3b   1.9 GB\n")
            stderr = ""
        with mock.patch.object(models.shutil, "which",
                               return_value="/usr/bin/ollama"):
            names = models.list_ollama_models(
                runner=lambda argv, **kw: Proc())
        self.assertEqual(names, ["llama3.2:1b", "qwen2.5:3b"])

    def test_llama_server_argv_validation(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        gguf = Path(tmp.name) / "m.gguf"
        gguf.write_bytes(b"x")
        argv = models.llama_server_argv(str(gguf), port=8081, ctx=8192,
                                        gpu_layers=0)
        self.assertEqual(argv[:3], ["llama-server", "-m", str(gguf)])
        self.assertIn("127.0.0.1", argv)
        with self.assertRaises(ValueError):
            models.llama_server_argv(str(gguf), host="0.0.0.0")
        with self.assertRaises(ValueError):
            models.llama_server_argv(str(gguf), port=99999)
        with self.assertRaises(ValueError):
            models.llama_server_argv(str(gguf), ctx=128)
        with self.assertRaises(ValueError):
            models.llama_server_argv(str(Path(tmp.name) / "no.gguf"))

    def test_gguf_listing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / "a.gguf").write_bytes(b"1234")
        (Path(tmp.name) / "ignore.txt").write_text("x")
        rows = models.list_gguf_models(tmp.name)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["size_bytes"], 4)


# ------------------------------------------------------------------ #
def _stub_bin(case, name, script):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    path = Path(tmp.name) / name
    path.write_text(script)
    path.chmod(0o755)
    return Path(tmp.name)


class VoiceTests(unittest.TestCase):
    def test_backends_absent_honest(self):
        empty = _stub_bin(self, "placeholder", "#!/bin/sh\nexit 0\n")
        with mock.patch.dict(os.environ,
                             {"PATH": str(empty)}):
            self.assertFalse(voice.stt_status()["available"])
            self.assertFalse(voice.tts_status()["available"])
            self.assertFalse(voice.recorder_status()["available"])
            listing = voice.list_devices("source")
            self.assertFalse(listing["available"])
            self.assertIn("system default", listing["detail"])

    def test_wake_word_not_supported(self):
        self.assertFalse(voice.WAKE_WORD["supported"])

    def test_whisper_cpp_transcription_with_stub(self):
        stub_dir = _stub_bin(self, "whisper-cli", f"""#!{sys.executable}
import sys
args = sys.argv[1:]
out = args[args.index('-of') + 1]
open(out + '.txt', 'w').write('hello from stub\\n')
""")
        base = _env_home(self)
        wav = base / "clip.wav"
        wav.write_bytes(b"RIFFfake")
        model = base / "ggml-tiny.bin"
        model.write_bytes(b"fake")
        with mock.patch.dict(os.environ,
                             {"PATH": str(stub_dir)}):
            self.assertTrue(voice.stt_status()["available"])
            text = voice.transcribe(str(wav),
                                    model_path=str(model),
                                    language="en")
        self.assertEqual(text, "hello from stub")
        with mock.patch.dict(os.environ,
                             {"PATH": str(stub_dir)}):
            with self.assertRaises(voice.VoiceError):
                voice.transcribe(str(wav), model_path="", language="en")

    def test_piper_speak_with_stub(self):
        stub_dir = _stub_bin(self, "piper", f"""#!{sys.executable}
import sys
args = sys.argv[1:]
out = args[args.index('--output_file') + 1]
sys.stdin.read()
open(out, 'wb').write(b'RIFFfake')
""")
        player_dir = _stub_bin(self, "pw-play", "#!/bin/sh\nexit 0\n")
        base = _env_home(self)
        voice_model = base / "voice.onnx"
        voice_model.write_bytes(b"x")
        path = str(stub_dir) + os.pathsep + str(player_dir)
        with mock.patch.dict(os.environ, {"PATH": path}):
            result = voice.speak("hello",
                                 piper_voice=str(voice_model))
        self.assertEqual(result["backend"], "piper")

    def test_espeak_fallback(self):
        stub_dir = _stub_bin(self, "espeak-ng", "#!/bin/sh\nexit 0\n")
        with mock.patch.dict(os.environ, {"PATH": str(stub_dir)}):
            status = voice.tts_status()
            self.assertEqual(status["backend"], "espeak-ng")
            result = voice.speak("hello")
        self.assertEqual(result["backend"], "espeak-ng")

    def test_recording_with_stub_pw_record(self):
        stub_dir = _stub_bin(self, "pw-record", f"""#!{sys.executable}
import sys, time
open(sys.argv[-1], 'wb').write(b'RIFF')
time.sleep(30)
""")
        base = _env_home(self)
        wav = base / "rec.wav"
        with mock.patch.dict(os.environ, {"PATH": str(stub_dir)}):
            self.assertTrue(voice.recorder_status()["available"])
            proc = voice.start_recording(str(wav))
            try:
                for _ in range(50):
                    if wav.is_file():
                        break
                    import time as _t; _t.sleep(0.05)
                self.assertTrue(wav.is_file())
            finally:
                voice.stop_recording(proc, timeout=3)
        self.assertIsNotNone(proc.poll())

    def test_pactl_device_listing(self):
        stub_dir = _stub_bin(self, "pactl", """#!/bin/sh
printf '1\\talsa_output.pci\\tmodule\\n2\\talsa_input.mic\\tmodule\\n'
""")
        with mock.patch.dict(os.environ, {"PATH": str(stub_dir)}):
            listing = voice.list_devices("source")
        self.assertTrue(listing["available"])
        self.assertEqual(len(listing["devices"]), 2)


class RenderTests(unittest.TestCase):
    def test_html_escaped(self):
        out = render.markdown_to_html("<script>alert(1)</script>")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)

    def test_code_block_highlighted_and_escaped(self):
        out = render.markdown_to_html("```python\ndef f():\n    return 1\n```")
        self.assertIn('<pre class="code"', out)
        self.assertIn("tok-kw", out)
        self.assertIn("def", out)

    def test_markup_and_safe_links(self):
        out = render.markdown_to_html(
            "# Title\n\n**bold** and *it*\n\n"
            "- one\n- two\n\n[ok](https://example.com) "
            "[bad](javascript:alert(1))")
        self.assertIn("<h3>", out)
        self.assertIn("<b>bold</b>", out)
        self.assertIn("<li>one</li>", out)
        self.assertIn('class="ext-link"', out)
        self.assertNotIn('href="javascript:', out)

    def test_plain_escapes(self):
        out = render.plain_to_html("<b>x</b>\nline2")
        self.assertIn("&lt;b&gt;", out)
        self.assertIn("<br/>", out)


class KnowledgeTests(unittest.TestCase):
    def test_topics_match(self):
        self.assertEqual(
            knowledge.answer("how do I change my wallpaper?")
            ["topic"], "wallpaper")
        self.assertEqual(
            knowledge.answer("how do I connect to Wi-Fi?")["topic"],
            "wifi")
        self.assertEqual(
            knowledge.answer("how do I restore a backup?")["topic"],
            "backup")
        self.assertEqual(
            knowledge.answer("what can you do?")["topic"],
            "capabilities")
        self.assertIsNotNone(
            knowledge.answer("does dayo ai send my data?"))

    def test_unknown_question_returns_none(self):
        self.assertIsNone(
            knowledge.answer("write me a poem about the moon"))

    def test_storage_answer_is_grounded(self):
        _env_home(self)
        hit = knowledge.answer("how much disk space is used?")
        self.assertIsNotNone(hit)
        self.assertIn("Device Manager", hit["text"])


class SourceHygieneTests(unittest.TestCase):
    def test_gui_and_cli_compile(self):
        import py_compile
        for src in (PKG / "usr" / "bin" / "dayo-ai-center",
                    PKG / "usr" / "bin" / "dayo-ai"):
            py_compile.compile(str(src), doraise=True)

    def test_no_hardcoded_keys_in_sources(self):
        offenders = []
        for path in PKG.rglob("*.py"):
            text = path.read_text(errors="ignore")
            for marker in ("sk-", "AIza", "OPENAI_API_KEY =",
                           "api_key = \""):
                if marker in text and "test" not in path.name:
                    offenders.append(f"{path.name}:{marker}")
        cli = (PKG / "usr" / "bin" / "dayo-ai").read_text()
        self.assertNotIn("environ", cli.replace("getpass", ""))
        self.assertEqual(offenders, [])

    def test_audit_log_mode(self):
        _env_home(self)
        actions.audit_event("test", "hello")
        path = actions.audit_path()
        self.assertTrue(path.is_file())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
