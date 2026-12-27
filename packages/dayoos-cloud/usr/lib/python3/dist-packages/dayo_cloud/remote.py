"""Secure remote access policy (Phase 21, §10–§11).

Policy-first and honest: Dayo code opens NO remote-access
listener. What exists:
- toggles (off by default) for WireGuard/SSH/health-report
  requests — enabling requires explicit confirmation and is
  audit-logged;
- environment status (ssh/sshd/wg presence);
- read-only health-report handling: a paired device may
  *request* the Phase 19 health summary over the sharing
  channel; it is served only when the user enabled
  `allow_health_report_requests`, contains statuses only
  (no files, no commands), and every request is logged.

Actual SSH/WireGuard sessions are run by the user with
external tools — Dayo provides policy, status, and docs,
never hidden access or remote root.
"""

import shutil

from . import audit, config as _cfg

TOOLS = {
    "ssh": "OpenSSH client (outbound sessions you start)",
    "sshd": "OpenSSH server (inbound — NOT started by Dayo; "
            "install/configure deliberately if ever wanted)",
    "wg": "WireGuard tools (wg/wg-quick)",
}


def tool_status():
    return {tool: {"present": shutil.which(tool) is not None,
                   "purpose": purpose}
            for tool, purpose in TOOLS.items()}


def policy(config=None):
    cfg = config or _cfg.load_config()
    remote = cfg.get("remote_access") or {}
    return {
        "enabled": bool(remote.get("enabled")),
        "wireguard": bool(remote.get("wireguard")),
        "ssh": bool(remote.get("ssh")),
        "allow_health_report_requests": bool(
            remote.get("allow_health_report_requests")),
        "tools": tool_status(),
        "detail": ("remote access OFF — no Dayo listener, "
                   "no inbound sessions"
                   if not remote.get("enabled") else
                   "remote-access features enabled by the "
                   "user; sessions still require your own "
                   "credentials/keys with external tools"),
    }


def set_enabled(enabled, *, confirm=False, config=None,
                save=None):
    if enabled and not confirm:
        raise ValueError(
            "enabling remote access requires explicit "
            "confirmation")
    cfg = config or _cfg.load_config()
    cfg.setdefault("remote_access", {})["enabled"] = bool(enabled)
    if save is None:
        _cfg.save_config(cfg)
    else:
        save(cfg)
    audit.record("remote.policy",
                 f"enabled={bool(enabled)}",
                 confirmed=bool(confirm))
    return policy(cfg)


def handle_health_request(peer_name="", config=None,
                          health_fn=None):
    """Serve a read-only health summary to a paired peer —
    only when the user enabled it. Logged either way."""
    cfg = config or _cfg.load_config()
    remote = cfg.get("remote_access") or {}
    allowed = bool(remote.get("enabled")
                   and remote.get(
                       "allow_health_report_requests"))
    audit.record("remote.health_request",
                 f"from {peer_name}", allowed=allowed)
    if not allowed:
        return {"served": False,
                "reason": "health-report requests are "
                          "disabled (Cloud Manager → "
                          "Remote Access)"}
    if health_fn is None:
        try:
            import sys
            sys.path.insert(0, "/usr/lib/python3/dist-packages")
            from dayo_maint import engine as maint  # noqa: PLC0415
            health_fn = lambda: maint.health_overview(  # noqa: E731
                record=False)["summary"]
        except Exception as exc:  # noqa: BLE001
            return {"served": False,
                    "reason": f"health engine unavailable: "
                              f"{exc}"}
    summary = health_fn()
    return {"served": True, "health_summary": summary,
            "detail": "status counts only — no commands "
                      "run, no files sent"}


def audit_tail(limit=30):
    return [e for e in audit.read(limit)
            if str(e.get("event", "")).startswith("remote.")]
