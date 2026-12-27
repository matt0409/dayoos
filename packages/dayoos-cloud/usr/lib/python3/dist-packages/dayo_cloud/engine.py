"""Dayo Cloud engine façade (Phase 21).

Coordinates account, devices, providers/sync, settings sync,
cloud backup, LAN sharing, clipboard policy, and remote
access policy. Every surface reports honest configured/
unconfigured state — there is no Dayo-operated cloud, and
the UI must never imply otherwise.
"""

import json
import time
from pathlib import Path

from . import (account, audit, backup_link, clipboard,  # noqa: F401
               config as _cfg, devices, providers,
               remote, settings_sync, sharing,
               sync_engine)

ENGINE_NAME = "dayo-cloud"
ENGINE_VERSION = "1.0.0"


class CloudEngineError(Exception):
    pass


def _inbox_path():
    return _cfg.data_home() / "share-inbox.jsonl"


def record_inbox(kind, payload, from_name=""):
    path = _inbox_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime()),
             "kind": kind, "from": from_name,
             "payload": payload}
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def inbox(limit=30):
    path = _inbox_path()
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))


def default_payload_handler(config=None):
    """Receiver-side handler for clipboard/notification/
    health payloads — toggle-gated, always logged."""
    cfg = config or _cfg.load_config()

    def handler(kind, payload, offer):
        from_name = offer.get("name", "")
        if kind == "clipboard":
            if not _cfg.privacy_enabled(cfg, "clipboard_sync"):
                return {"stored": False,
                        "reason": "clipboard sync disabled "
                                  "on this device"}
            verdict = clipboard.classify(
                payload.get("text", ""))
            if verdict["sensitive"]:
                return {"stored": False,
                        "reason": "sensitive content "
                                  "refused: " + "; ".join(
                                      verdict["reasons"])}
            record_inbox("clipboard", payload, from_name)
            audit.record("share.clipboard_received",
                         from_name)
            return {"stored": True}
        if kind == "notification":
            if not _cfg.privacy_enabled(
                    cfg, "notification_sync"):
                return {"stored": False,
                        "reason": "device notifications "
                                  "disabled"}
            record_inbox("notification", payload, from_name)
            return {"stored": True}
        if kind == "health-request":
            return remote.handle_health_request(
                peer_name=from_name, config=cfg)
        return {"stored": False,
                "reason": f"unknown payload kind {kind!r}"}
    return handler


def explain_with_ai(topic, payload):
    """Read-only AI explanation via Phase 17 (never a data
    path: summaries only, no file contents)."""
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_ai import engine as ai  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider enabled — "
                              "built-in status text is used "
                              "instead"}
        prompt = (
            f"Explain this Dayo OS cloud {topic} status for "
            f"the user in plain language. Do not suggest "
            f"sharing credentials or files:\n"
            + json.dumps(payload, default=str)[:3000])
        result = assistant.ask(prompt)
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer") or result.get("text")
                      or result.get("content") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "note": "AI text only — no cloud action "
                        "was taken."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}


def overview(config=None):
    cfg = config or _cfg.load_config()
    sync_cfg = cfg.get("sync") or {}
    prov = None
    provider_state = "not configured"
    if sync_cfg.get("enabled"):
        try:
            prov = providers.make_provider(cfg)
            provider_state = f"{prov.name} reachable setup"
        except providers.ProviderError as exc:
            provider_state = f"configured but unusable: {exc}"
    state = sync_engine.load_state()
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "account": account.status(cfg),
        "device": devices.this_device(cfg),
        "sync": {
            "enabled": bool(sync_cfg.get("enabled")),
            "paused": bool(sync_cfg.get("paused")),
            "provider": sync_cfg.get("provider", "none"),
            "provider_state": provider_state,
            "last_sync": state.get("last_sync"),
            "known_files": len(state.get("files") or {}),
            "queued": len(sync_engine.pending_queue()),
        },
        "settings_sync": (cfg.get("settings_sync") or {}),
        "backup": backup_link.status(cfg),
        "sharing": {
            "enabled": bool((cfg.get("sharing") or {}).get(
                "enabled")),
            "paired_devices": len(
                devices.list_devices()["paired"]),
        },
        "remote_access": remote.policy(cfg),
        "detail": "Cloud is optional and off unless you "
                  "configure it; Dayo operates no account or "
                  "storage backend.",
    }
