"""Firewall integration (§8) — Security Center owns it.

Dayo ISO runs exactly one firewall stack: nftables
driven by `dayo_security` (Phase 14), with confirmed
apply, lockout warnings and restore. Network Center
*delegates* — status, desired rules and apply all go
through that engine. This module never flushes rules,
never starts UFW/firewalld, and surfaces Security
Center's warnings verbatim before any change.
"""

import copy
import sys
from pathlib import Path

from . import audit, proc as _proc


class FirewallError(Exception):
    pass


def _security_engine():
    try:
        from dayo_security import engine as sec
        return sec
    except Exception:  # noqa: BLE001 - dev-tree fallback
        here = Path(__file__).resolve()
        candidates = [
            Path("/usr/lib/python3/dist-packages"),
            here.parents[6] / "dayoos-security" / "usr"
            / "lib" / "python3" / "dist-packages",
        ]
        for cand in candidates:
            if (cand / "dayo_security").is_dir():
                sys.path.insert(0, str(cand))
                try:
                    from dayo_security import engine as sec
                    return sec
                except Exception:  # noqa: BLE001
                    continue
    return None


def _adapter(runner):
    def call(argv):
        return _proc.run(list(argv), timeout=30,
                         runner=runner)
    return call


def status(runner=None):
    sec = _security_engine()
    if sec is None:
        return {"available": False,
                "detail": "Security Center engine "
                          "(dayo_security) not importable "
                          "on this system"}
    try:
        current = sec.firewall_status(
            runner=_adapter(runner))
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"firewall status failed: {exc}"}
    try:
        desired = sec.load_desired_firewall()
        warnings = sec.firewall_warnings(desired)
    except Exception as exc:  # noqa: BLE001
        desired, warnings = None, [str(exc)]
    return {"available": True, "via": "dayo_security",
            "status": current, "desired": desired,
            "warnings": warnings,
            "recovery": "Security Center > Firewall > "
                        "Restore previous configuration "
                        "(or Network Center cannot undo "
                        "a lockout for you — confirm "
                        "warnings first)"}


def set_enabled(enabled, confirm=False,
                acknowledge_risk=False, runner=None):
    """Enable/disable via Security Center's executor."""
    if not confirm:
        raise FirewallError(
            "changing the firewall requires explicit "
            "confirmation")
    sec = _security_engine()
    if sec is None:
        raise FirewallError(
            "Security Center engine unavailable; manage "
            "the firewall from Security Center")
    cfg = copy.deepcopy(sec.load_desired_firewall())
    cfg["enabled"] = bool(enabled)
    try:
        sec.validate_firewall_config(cfg)
        result = sec.apply_firewall(
            cfg, confirm=True,
            acknowledge_risk=acknowledge_risk,
            runner=_adapter(runner))
    except Exception as exc:  # noqa: BLE001
        raise FirewallError(str(exc)) from exc
    audit.history("firewall.set_enabled",
                  "on" if enabled else "off")
    audit.record("firewall.set_enabled",
                 "on" if enabled else "off")
    return {"enabled": bool(enabled), **result,
            "via": "Security Center (dayo_security)"}


def add_rule(rule, confirm=False, runner=None):
    """Stage a rule in the desired config (not applied
    until enable/apply through Security Center)."""
    if not confirm:
        raise FirewallError(
            "adding a firewall rule requires explicit "
            "confirmation")
    direction = (rule or {}).get("direction")
    action = (rule or {}).get("action")
    port = str((rule or {}).get("port", "")).strip()
    if direction not in ("in", "out"):
        raise FirewallError("rule direction must be in/out")
    if action not in ("allow", "deny"):
        raise FirewallError("rule action must be allow/deny")
    if not port.isdigit() or not (1 <= int(port) <= 65535):
        raise FirewallError("rule port must be 1-65535")
    sec = _security_engine()
    if sec is None:
        raise FirewallError(
            "Security Center engine unavailable")
    staged = {"direction": direction, "action": action,
              "port": port}
    if rule.get("protocol"):
        staged["protocol"] = rule["protocol"]
    try:
        sec.firewall_add_rule(staged)
    except Exception as exc:  # noqa: BLE001
        raise FirewallError(str(exc)) from exc
    audit.history("firewall.rule_add",
                  f"{direction} {action} {port}")
    return {"staged": staged,
            "note": "rule saved to desired config; "
                    "apply via Security Center or "
                    "Network Center enable — staging "
                    "alone changes no kernel rules"}


def remove_rule(rule_id, confirm=False, runner=None):
    if not confirm:
        raise FirewallError(
            "removing a firewall rule requires explicit "
            "confirmation")
    sec = _security_engine()
    if sec is None:
        raise FirewallError(
            "Security Center engine unavailable")
    try:
        sec.firewall_remove_rule(rule_id)
    except Exception as exc:  # noqa: BLE001
        raise FirewallError(str(exc)) from exc
    audit.history("firewall.rule_remove", str(rule_id))
    return {"removed": rule_id,
            "note": "staged config updated; apply to "
                    "change kernel rules"}
