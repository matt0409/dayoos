"""Cross-device clipboard policy (Phase 21, §9).

Clipboard sync is OFF by default, requires explicit pairing,
and refuses sensitive-looking content: passwords, tokens,
API keys, payment card numbers, private keys. The classifier
is deliberately conservative (false refusals are safe;
false syncs are not). Transport reuses the paired sharing
channel (@sharing.send_payload kind="clipboard").
"""

import re

_PATTERNS = [
    (re.compile(r"(?i)\b(password|passwd|pwd)\b\s*[:=]"),
     "looks like a password assignment"),
    (re.compile(r"(?i)\bBearer\s+\S{8,}"), "bearer token"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
     "private key material"),
    (re.compile(r"\b(?:sk|ghp|AKIA)[-_A-Za-z0-9]{8,}"),
     "API key/token shape"),
    (re.compile(r"\b\d{13,19}\b"),
     "possible payment card number"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|access[_-]?token)"
                r"\b\s*[:=]\s*\S{6,}"),
     "secret assignment"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b\s*[:]\s*\S{4,}"),
     "credential pair (user:secret)"),
]

MAX_CHARS = 1_000_000


def classify(text):
    """{sensitive, reasons} — sensitive ⇒ never sync."""
    reasons = []
    body = text or ""
    for pattern, why in _PATTERNS:
        if pattern.search(body):
            reasons.append(why)
    return {"sensitive": bool(reasons), "reasons": reasons,
            "chars": len(body)}


def prepare(text, config=None):
    """Gate a clipboard send: toggle + classifier + size."""
    from . import config as _cfg
    cfg = config or _cfg.load_config()
    sharing = cfg.get("sharing") or {}
    if not sharing.get("clipboard_sync"):
        return {"allowed": False,
                "reason": "clipboard sync is disabled "
                          "(Cloud Manager → Privacy)"}
    verdict = classify(text)
    if verdict["sensitive"]:
        return {"allowed": False,
                "reason": "sensitive content refused: "
                          + "; ".join(verdict["reasons"])}
    if len(text or "") > MAX_CHARS:
        return {"allowed": False,
                "reason": f"over {MAX_CHARS} chars"}
    return {"allowed": True, "text": text,
            "detail": "cleared to send to a paired device"}


def send_to_peer(host, port, text, code, config=None):
    from . import sharing as _sharing
    gate = prepare(text, config=config)
    if not gate["allowed"]:
        from . import audit
        audit.record("clipboard.refused", gate["reason"])
        return {"sent": False, "reason": gate["reason"]}
    result = _sharing.send_payload(
        host, port, "clipboard", {"text": gate["text"]}, code)
    return {"sent": bool(result.get("ok")), **result}
