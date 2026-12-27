"""AI provider backends for Dayo AI (Phase 17).

Local providers (nothing leaves the machine):
- Ollama      — http://127.0.0.1:11434  (/api/tags, /api/chat)
- llama.cpp   — llama-server OpenAI-compatible API on loopback

Cloud providers (explicit opt-in + API key required):
- OpenAI, OpenRouter — OpenAI-compatible /chat/completions
- Google Gemini      — :generateContent
- Anthropic          — /v1/messages

All HTTP goes through urllib (stdlib). API keys travel only in
Authorization/x-api-key headers — never in URLs, logs or errors.
Streaming is implemented for Ollama (NDJSON) and OpenAI-compatible
providers (SSE); Gemini/Anthropic use single-shot requests in v1.
"""

import json
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, field


class ProviderError(Exception):
    """A provider request failed (HTTP error, bad payload...)."""


class ProviderUnavailable(ProviderError):
    """The provider endpoint is not reachable / not configured."""


class Cancelled(ProviderError):
    """The user cancelled generation (streaming providers)."""


@dataclass
class ProviderStatus:
    id: str
    name: str
    kind: str                      # 'local' | 'cloud'
    available: bool
    detail: str
    models: list = field(default_factory=list)
    has_key: bool = False


def _snippet(body, limit=300):
    try:
        text = body.decode("utf-8", "replace") if isinstance(
            body, (bytes, bytearray)) else str(body)
    except Exception:  # noqa: BLE001
        return ""
    return " ".join(text.split())[:limit]


def _request(method, url, payload=None, headers=None, timeout=30):
    """Return (status, parsed_json_or_None, raw_bytes). Never raises
    for HTTP errors — raises ProviderUnavailable for network ones."""
    data = None
    hdrs = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read() if hasattr(exc, "read") else b""
        return exc.code, None, raw
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderUnavailable(f"cannot reach {url}: {exc}") from exc
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except Exception:  # noqa: BLE001
        parsed = None
    return status, parsed, raw


def _open_stream(url, payload, headers=None, timeout=300):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers=hdrs)
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        body = exc.read() if hasattr(exc, "read") else b""
        raise ProviderError(
            f"HTTP {exc.code}: {_snippet(body)}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderUnavailable(f"cannot reach {url}: {exc}") from exc


def _check_cancel(event):
    if event is not None and event.is_set():
        raise Cancelled("generation cancelled by user")


class BaseProvider:
    id = "base"
    name = "Provider"
    kind = "local"

    def __init__(self, cfg=None, credentials=None):
        self.cfg = cfg or {}
        self.credentials = credentials
        self.base_url = (self.cfg.get("base_url") or "").rstrip("/")

    @property
    def enabled(self):
        return bool(self.cfg.get("enabled", True))

    def _key(self):
        if self.credentials is None:
            return None
        try:
            return self.credentials.get(self.id)
        except Exception:  # noqa: BLE001
            return None

    def status(self):  # pragma: no cover - overridden
        return ProviderStatus(self.id, self.name, self.kind, False,
                              "not implemented")

    def list_models(self):  # pragma: no cover - overridden
        return []

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):  # pragma: no cover
        raise NotImplementedError


class OllamaProvider(BaseProvider):
    """Local Ollama server. Models: GET /api/tags. Chat: /api/chat."""

    id = "ollama"
    name = "Ollama (local)"
    kind = "local"

    def list_models(self):
        status, parsed, raw = _request(
            "GET", f"{self.base_url}/api/tags", timeout=5)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderUnavailable(
                f"Ollama not reachable at {self.base_url} "
                f"(HTTP {status or '?'})")
        return [m.get("name", "") for m in parsed.get("models", [])
                if isinstance(m, dict) and m.get("name")]

    def status(self):
        if not self.enabled:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "disabled in Dayo AI settings")
        try:
            models = self.list_models()
        except ProviderUnavailable as exc:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  f"{exc} — install Ollama and run "
                                  f"`ollama serve`, or pick another "
                                  f"provider")
        return ProviderStatus(
            self.id, self.name, self.kind, True,
            f"running at {self.base_url}", models=models)

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        if not model:
            raise ProviderError("no Ollama model selected")
        payload_msgs = [{"role": m["role"], "content": m["content"]}
                        for m in messages]
        payload = {"model": model, "messages": payload_msgs,
                   "stream": on_token is not None}
        if images:
            payload["messages"] = payload_msgs[:-1] + [
                {**payload_msgs[-1], "images": images}]
        if on_token is None:
            status, parsed, raw = _request(
                "POST", f"{self.base_url}/api/chat", payload,
                timeout=timeout)
            if status != 200 or not isinstance(parsed, dict):
                raise ProviderError(
                    f"Ollama chat failed (HTTP {status}): "
                    f"{_snippet(raw)}")
            return (parsed.get("message") or {}).get("content", "")
        parts = []
        with _open_stream(f"{self.base_url}/api/chat", payload,
                          timeout=timeout) as resp:
            for raw_line in resp:
                _check_cancel(cancel_event)
                line = raw_line.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                delta = (obj.get("message") or {}).get("content", "")
                if delta:
                    parts.append(delta)
                    on_token(delta)
                if obj.get("done"):
                    break
        return "".join(parts)


class LlamaCppProvider(BaseProvider):
    """llama-server (llama.cpp) OpenAI-compatible API on loopback."""

    id = "llama_cpp"
    name = "llama.cpp server (local)"
    kind = "local"

    def __init__(self, cfg=None, credentials=None):
        super().__init__(cfg, credentials)
        # llama-server serves the OpenAI-compatible API under /v1;
        # normalize so both short (host:port) and full base URLs work.
        if self.base_url and not self.base_url.endswith("/v1"):
            self.base_url += "/v1"

    def list_models(self):
        status, parsed, _raw = _request(
            "GET", f"{self.base_url}/models", timeout=5)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderUnavailable(
                f"llama-server not reachable at {self.base_url} "
                f"(HTTP {status or '?'})")
        return [m.get("id", "") for m in parsed.get("data", [])
                if isinstance(m, dict) and m.get("id")]

    def status(self):
        if not self.enabled:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "disabled in Dayo AI settings")
        try:
            models = self.list_models()
        except ProviderUnavailable as exc:
            return ProviderStatus(
                self.id, self.name, self.kind, False,
                f"{exc} — start llama-server with a GGUF model "
                f"(Dayo AI → Settings → Local models)")
        return ProviderStatus(
            self.id, self.name, self.kind, True,
            f"running at {self.base_url}", models=models)

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        return _openai_compatible_chat(
            self, messages, model, headers=None, on_token=on_token,
            cancel_event=cancel_event, timeout=timeout)


class OpenAICompatProvider(BaseProvider):
    """OpenAI / OpenRouter chat completions (cloud, key required)."""

    kind = "cloud"

    def __init__(self, pid, name, cfg=None, credentials=None):
        super().__init__(cfg, credentials)
        self.id = pid
        self.name = name

    def _headers(self):
        key = self._key()
        if not key:
            raise ProviderUnavailable(
                f"no API key stored for {self.name} — add one in "
                f"Dayo AI Settings → Cloud providers")
        return {"Authorization": f"Bearer {key}"}

    def list_models(self):
        status, parsed, raw = _request(
            "GET", f"{self.base_url}/models", headers=self._headers(),
            timeout=15)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"listing models failed (HTTP {status}): "
                f"{_snippet(raw)}")
        return [m.get("id", "") for m in parsed.get("data", [])
                if isinstance(m, dict) and m.get("id")]

    def status(self):
        has_key = bool(self._key())
        if not self.enabled:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "disabled in Dayo AI settings",
                                  has_key=has_key)
        if not has_key:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "no API key stored", has_key=False)
        try:
            models = self.list_models()
        except ProviderError as exc:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  str(exc), has_key=True)
        return ProviderStatus(self.id, self.name, self.kind, True,
                              f"connected to {self.base_url}",
                              models=models, has_key=True)

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        if not model:
            raise ProviderError(f"no model selected for {self.name}")
        return _openai_compatible_chat(
            self, messages, model, headers=self._headers(),
            on_token=on_token, cancel_event=cancel_event,
            timeout=timeout, images=images)


def _openai_compatible_chat(provider, messages, model, headers=None,
                            on_token=None, cancel_event=None,
                            timeout=300, images=None):
    payload_msgs = []
    for m in messages:
        payload_msgs.append({"role": m["role"], "content": m["content"]})
    if images and payload_msgs:
        content = [{"type": "text", "text": payload_msgs[-1]["content"]}]
        for img in images:
            content.append({"type": "image_url", "image_url": {
                "url": f"data:image/png;base64,{img}"}})
        payload_msgs[-1] = {"role": payload_msgs[-1]["role"],
                            "content": content}
    payload = {"model": model, "messages": payload_msgs,
               "stream": on_token is not None}
    url = f"{provider.base_url}/chat/completions"
    if on_token is None:
        status, parsed, raw = _request("POST", url, payload,
                                       headers=headers, timeout=timeout)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"{provider.name} request failed (HTTP {status}): "
                f"{_snippet(raw)}")
        choices = parsed.get("choices") or []
        if not choices:
            raise ProviderError(f"{provider.name} returned no choices")
        return (choices[0].get("message") or {}).get("content", "") or ""
    parts = []
    with _open_stream(url, payload, headers=headers,
                      timeout=timeout) as resp:
        for raw_line in resp:
            _check_cancel(cancel_event)
            line = raw_line.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(obj, dict) and obj.get("error"):
                raise ProviderError(f"{provider.name} error: "
                                    f"{_snippet(str(obj['error']))}")
            choices = obj.get("choices") or []
            if choices:
                delta = (choices[0].get("delta") or {}).get("content", "")
                if delta:
                    parts.append(delta)
                    on_token(delta)
    return "".join(parts)


class GeminiProvider(BaseProvider):
    """Google Gemini generateContent (cloud, key required)."""

    id = "gemini"
    name = "Google Gemini (cloud)"
    kind = "cloud"

    def _headers(self):
        key = self._key()
        if not key:
            raise ProviderUnavailable(
                "no API key stored for Google Gemini — add one in "
                "Dayo AI Settings → Cloud providers")
        # Key in a header, never in the URL (URLs end up in logs).
        return {"x-goog-api-key": key}

    def list_models(self):
        status, parsed, raw = _request(
            "GET", f"{self.base_url}/models", headers=self._headers(),
            timeout=15)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"listing Gemini models failed (HTTP {status}): "
                f"{_snippet(raw)}")
        models = []
        for m in parsed.get("models", []):
            name = m.get("name", "")
            if name.startswith("models/"):
                name = name[len("models/"):]
            methods = m.get("supportedGenerationMethods") or []
            if name and (not methods or "generateContent" in methods):
                models.append(name)
        return models

    def status(self):
        has_key = bool(self._key())
        if not self.enabled:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "disabled in Dayo AI settings",
                                  has_key=has_key)
        if not has_key:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "no API key stored", has_key=False)
        try:
            models = self.list_models()
        except ProviderError as exc:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  str(exc), has_key=True)
        return ProviderStatus(self.id, self.name, self.kind, True,
                              f"connected to {self.base_url}",
                              models=models, has_key=True)

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        if not model:
            raise ProviderError("no model selected for Google Gemini")
        system = "\n".join(m["content"] for m in messages
                           if m["role"] == "system")
        contents = []
        for m in messages:
            if m["role"] == "system":
                continue
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [
                {"text": m["content"]}]})
        payload = {"contents": contents}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        status, parsed, raw = _request(
            "POST", f"{self.base_url}/models/{model}:generateContent",
            payload, headers=self._headers(), timeout=timeout)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"Gemini request failed (HTTP {status}): "
                f"{_snippet(raw)}")
        candidates = parsed.get("candidates") or []
        if not candidates:
            raise ProviderError("Gemini returned no candidates")
        parts = ((candidates[0].get("content") or {}).get("parts")
                 or [])
        text = "".join(p.get("text", "") for p in parts
                       if isinstance(p, dict))
        if on_token and text:
            on_token(text)
        return text


class AnthropicProvider(BaseProvider):
    """Anthropic Messages API (cloud, key required)."""

    id = "anthropic"
    name = "Anthropic Claude (cloud)"
    kind = "cloud"

    def _headers(self):
        key = self._key()
        if not key:
            raise ProviderUnavailable(
                "no API key stored for Anthropic — add one in "
                "Dayo AI Settings → Cloud providers")
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}

    def list_models(self):
        status, parsed, raw = _request(
            "GET", f"{self.base_url}/models", headers=self._headers(),
            timeout=15)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"listing Anthropic models failed (HTTP {status}): "
                f"{_snippet(raw)}")
        return [m.get("id", "") for m in parsed.get("data", [])
                if isinstance(m, dict) and m.get("id")]

    def status(self):
        has_key = bool(self._key())
        if not self.enabled:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "disabled in Dayo AI settings",
                                  has_key=has_key)
        if not has_key:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  "no API key stored", has_key=False)
        try:
            models = self.list_models()
        except ProviderError as exc:
            return ProviderStatus(self.id, self.name, self.kind, False,
                                  str(exc), has_key=True)
        return ProviderStatus(self.id, self.name, self.kind, True,
                              f"connected to {self.base_url}",
                              models=models, has_key=True)

    def chat(self, messages, model, *, on_token=None,
             cancel_event=None, timeout=300, images=None):
        if not model:
            raise ProviderError("no model selected for Anthropic")
        system = "\n".join(m["content"] for m in messages
                           if m["role"] == "system")
        msgs = [{"role": m["role"], "content": m["content"]}
                for m in messages if m["role"] in ("user", "assistant")]
        payload = {"model": model, "messages": msgs, "max_tokens": 4096}
        if system:
            payload["system"] = system
        status, parsed, raw = _request(
            "POST", f"{self.base_url}/messages", payload,
            headers=self._headers(), timeout=timeout)
        if status != 200 or not isinstance(parsed, dict):
            raise ProviderError(
                f"Anthropic request failed (HTTP {status}): "
                f"{_snippet(raw)}")
        text = "".join(b.get("text", "") for b in parsed.get("content", [])
                       if isinstance(b, dict) and b.get("type") == "text")
        if on_token and text:
            on_token(text)
        return text


def build_providers(config, credentials=None):
    """Instantiate all providers from config (dict id -> provider)."""
    pcfg = (config or {}).get("providers", {}) or {}
    providers = {
        "ollama": OllamaProvider(pcfg.get("ollama", {}), credentials),
        "llama_cpp": LlamaCppProvider(pcfg.get("llama_cpp", {}),
                                      credentials),
        "openai": OpenAICompatProvider(
            "openai", "OpenAI (cloud)", pcfg.get("openai", {}),
            credentials),
        "openrouter": OpenAICompatProvider(
            "openrouter", "OpenRouter (cloud)",
            pcfg.get("openrouter", {}), credentials),
        "gemini": GeminiProvider(pcfg.get("gemini", {}), credentials),
        "anthropic": AnthropicProvider(pcfg.get("anthropic", {}),
                                       credentials),
    }
    return providers


# Re-export for callers that want a cancel token without importing
# threading themselves.
def new_cancel_event():
    return threading.Event()
