"""Dayo Security Center engine (Phase 14).

Real mechanisms only:
  * firewall: nftables (single manager — no ufw/firewalld conflicts),
    rendered from a validated desired-config; applying writes
    /etc/nftables.conf through a pkexec'd internal subcommand after
    recording the previous file for rollback, with lockout-risk
    warnings that must be explicitly acknowledged;
  * malware: ClamAV on-demand scanning (clamscan/clamdscan) when
    installed; quarantine moves files (never deletes) behind
    confirmation; NO real-time protection is claimed;
  * applications: Flatpak permission inventory from
    `flatpak info --show-permissions`; network revoke via real
    `flatpak override --noshare=network`;
  * accounts/integrity/network: /etc/passwd (never /etc/shadow),
    loginctl/last, login.defs policy, efivars Secure Boot, kernel
    module-signing sysctls, apt sources trusted=yes scan, critical
    file modes (stat only), /proc/net listening sockets;
  * updates: Phase 11 `dayo_updates.check_updates()` classification
    reused verbatim (security authority = source archive).

Statuses distinguish enabled / disabled / unsupported / unknown /
degraded / warning / attention. There is deliberately NO numeric
security score: no defensible weighting exists for heterogeneous
controls, so the assessment reports each control transparently.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import shutil
import stat as statmod
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

APP_NAME = "dayo-security"

# Protection states (shared vocabulary across the whole center)
ENABLED = "enabled"
DISABLED = "disabled"
UNSUPPORTED = "unsupported"
UNKNOWN = "unknown"
DEGRADED = "degraded"
WARNING = "warning"
ATTENTION = "attention"


class SecurityError(Exception):
    pass


class ConfirmationRequired(SecurityError):
    pass


class ProtectedError(SecurityError):
    pass


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _read(path, default=None):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return default


def _run(args, timeout=30, input_text=None):
    try:
        proc = subprocess.run(args, capture_output=True, text=True,
                              timeout=timeout, input=input_text)
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _which(tool):
    return shutil.which(tool)


def _is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"Confirmation required for: {what}. Nothing was changed.")


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def data_home():
    xdg = os.environ.get("XDG_DATA_HOME")
    return Path(xdg) if xdg else Path.home() / ".local" / "share"


def config_home():
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return Path(xdg) if xdg else Path.home() / ".config"


def security_data_dir():
    return data_home() / "dayoos" / "security"


def _user_state_path():
    return security_data_dir() / "state.json"


def _sys_state_path():
    return Path(os.environ.get("DAYO_SECURITY_SYS_STATE",
                               "/etc/dayoos/security-state.json"))


def nft_conf_path():
    return Path(os.environ.get("DAYO_SECURITY_NFT_CONF",
                               "/etc/nftables.conf"))


def proc_root():
    return Path(os.environ.get("DAYO_SECURITY_PROC_ROOT", "/proc"))


def sys_root():
    return Path(os.environ.get("DAYO_SECURITY_SYS_ROOT", "/sys"))


def etc_root():
    return Path(os.environ.get("DAYO_SECURITY_ETC_ROOT", "/etc"))


def _load_json(path, default):
    raw = _read(path, "")
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except ValueError:
            pass
    return default


def load_user_state():
    return _load_json(_user_state_path(),
                      {"firewall_desired": None, "applied": {},
                       "last_notified": {}})


def save_user_state(state):
    path = _user_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n")


def history_path():
    return security_data_dir() / "history.jsonl"


def record_event(kind, detail, meta=None):
    """Append one security history event (our own actions + detections)."""
    entry = {"at": _now_iso(), "kind": kind, "detail": str(detail)[:500],
             "meta": meta or {}}
    path = history_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # history is best-effort; the action itself already happened
    return entry


def read_history(limit=200):
    events = []
    for line in (_read(history_path(), "") or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    return events[-limit:]


def _updates():
    try:
        from dayo_updates import engine as upd
        return upd
    except ImportError:
        return None


def _appcenter():
    try:
        from dayo_appcenter import engine as ac
        return ac
    except ImportError:
        return None


def _backup():
    try:
        from dayo_backup import engine as backup
        return backup
    except ImportError:
        return None


def _compat():
    try:
        from dayo_compat import engine as compat
        return compat
    except ImportError:
        return None


# --------------------------------------------------------------------------- #
# Firewall: nftables desired-config -> rendered ruleset -> recorded apply
# --------------------------------------------------------------------------- #
def default_firewall_config():
    return {"enabled": True, "inbound_policy": "deny",
            "outbound_policy": "allow", "rules": []}


def validate_firewall_config(cfg):
    if not isinstance(cfg, dict):
        raise SecurityError("firewall config must be a mapping")
    for key in ("inbound_policy", "outbound_policy"):
        if cfg.get(key) not in ("allow", "deny"):
            raise SecurityError(f"{key} must be 'allow' or 'deny'")
    if not isinstance(cfg.get("enabled", True), bool):
        raise SecurityError("enabled must be true or false")
    for rule in cfg.get("rules", []):
        if rule.get("direction") not in ("in", "out"):
            raise SecurityError(f"rule direction invalid: {rule!r}")
        if rule.get("action") not in ("allow", "deny"):
            raise SecurityError(f"rule action invalid: {rule!r}")
        if rule.get("protocol", "any") not in ("tcp", "udp", "any"):
            raise SecurityError(f"rule protocol invalid: {rule!r}")
        port = rule.get("port")
        if port is not None:
            _validate_port_spec(str(port))
        source = rule.get("source")
        if source:
            try:
                ipaddress.ip_network(str(source), strict=False)
            except ValueError as exc:
                raise SecurityError(f"invalid source network "
                                    f"{source!r}: {exc}") from exc
        iface = rule.get("interface")
        if iface and not re.match(r"^[A-Za-z0-9_.\-]{1,15}$", str(iface)):
            raise SecurityError(f"invalid interface name {iface!r}")
    return cfg


def _validate_port_spec(spec):
    m = re.match(r"^(\d{1,5})(?:-(\d{1,5}))?$", spec)
    if not m:
        raise SecurityError(f"invalid port spec {spec!r} "
                            "(want e.g. 22 or 8000-9000)")
    lo = int(m.group(1))
    hi = int(m.group(2) or lo)
    if not (1 <= lo <= 65535 and 1 <= hi <= 65535 and lo <= hi):
        raise SecurityError(f"port range out of bounds: {spec!r}")


def _rule_expr(rule):
    parts = []
    direction = rule["direction"]
    if rule.get("interface"):
        parts.append(f"{'iifname' if direction == 'in' else 'oifname'}"
                     f" \"{rule['interface']}\"")
    if rule.get("source"):
        net = ipaddress.ip_network(str(rule["source"]), strict=False)
        family = "ip6" if net.version == 6 else "ip"
        if direction == "in":
            parts.append(f"{family} saddr {net}")
        else:
            parts.append(f"{family} daddr {net}")
    proto = rule.get("protocol", "any")
    if proto in ("tcp", "udp"):
        parts.append(proto)
    if rule.get("port"):
        key = "dport" if direction in ("in",) else "dport"
        parts.append(f"{key} {rule['port']}")
    parts.append("accept" if rule["action"] == "allow" else "drop")
    return " ".join(parts)


def render_nftables(cfg):
    """Render the full managed ruleset deterministically."""
    validate_firewall_config(cfg)
    out = ["#!/usr/sbin/nft -f", "# Managed by Dayo Security Center.", 
           "flush ruleset"]
    if not cfg.get("enabled", True):
        return "\n".join(out) + "\n"

    def policy_word(p):
        return "drop" if p == "deny" else "accept"

    out.append("table inet dayo_filter {")
    out.append("    chain input {")
    out.append(f"        type filter hook input priority 0; "
               f"policy {policy_word(cfg['inbound_policy'])};")
    out.append('        iif "lo" accept')
    out.append("        ct state established,related accept")
    for rule in cfg.get("rules", []):
        if rule["direction"] == "in":
            out.append(f"        {_rule_expr(rule)}")
    out.append("    }")
    out.append("    chain forward {")
    out.append("        type filter hook forward priority 0; "
               "policy drop;")
    out.append("    }")
    out.append("    chain output {")
    out.append(f"        type filter hook output priority 0; "
               f"policy {policy_word(cfg['outbound_policy'])};")
    out.append("        oif \"lo\" accept")
    out.append("        ct state established,related accept")
    for rule in cfg.get("rules", []):
        if rule["direction"] == "out":
            out.append(f"        {_rule_expr(rule)}")
    out.append("    }")
    out.append("}")
    return "\n".join(out) + "\n"


def firewall_warnings(cfg):
    """Lockout / foot-gun analysis of a desired config (pure)."""
    warnings = []
    if not cfg.get("enabled", True):
        return ["Firewall will be DISABLED: all ports become reachable "
                "as the kernel default. Re-enable from Security Center "
                "or `dayo-security firewall enable`."]
    rules = cfg.get("rules", [])
    has_ssh_allow = any(
        r["direction"] == "in" and r["action"] == "allow"
        and str(r.get("port", "")).split("-")[0] == "22"
        for r in rules)
    if cfg["inbound_policy"] == "deny" and not has_ssh_allow:
        warnings.append(
            "Inbound default is DENY and no rule allows port 22 (SSH). "
            "If you administer this machine over SSH, new connections "
            "will be refused (existing sessions stay connected) until "
            "you add an allow rule or open the Security Center locally.")
    if cfg["outbound_policy"] == "deny":
        warnings.append(
            "Outbound default is DENY: DNS, updates and most client "
            "traffic will fail unless you add explicit allow rules. "
            "This is the most common self-lockout on desktops.")
    if cfg["inbound_policy"] == "allow" and cfg["outbound_policy"] == "allow":
        warnings.append(
            "Both directions default to ALLOW; the firewall adds "
            "little protection in this configuration.")
    return warnings


def load_desired_firewall():
    state = load_user_state()
    cfg = state.get("firewall_desired")
    if isinstance(cfg, dict):
        return cfg
    # Fall back to whatever is currently in /etc/nftables.conf markers.
    return default_firewall_config()


def save_desired_firewall(cfg):
    validate_firewall_config(cfg)
    state = load_user_state()
    state["firewall_desired"] = cfg
    save_user_state(state)
    return cfg


def firewall_add_rule(rule):
    cfg = load_desired_firewall()
    validate_firewall_config({**cfg, "rules": cfg.get("rules", []) + [rule]})
    cfg.setdefault("rules", []).append(rule)
    return save_desired_firewall(cfg)


def firewall_remove_rule(rule_id):
    cfg = load_desired_firewall()
    before = cfg.get("rules", [])
    cfg["rules"] = [r for r in before if r.get("id") != rule_id]
    if len(cfg["rules"]) == len(before):
        raise SecurityError(f"No firewall rule with id {rule_id!r}")
    return save_desired_firewall(cfg)


def _apply_firewall_internal(cfg, nft_conf, sys_state_path, runner,
                             acknowledge_risk=False):
    """Privileged path (runs under pkexec via the internal CLI mode).

    Records the previous nftables.conf content in the system state
    file BEFORE overwriting, syntax-checks with `nft -c`, applies,
    and enables the nftables service. Rolls the file back on failure.
    """
    validate_firewall_config(cfg)
    warnings = firewall_warnings(cfg)
    lockout = [w for w in warnings if "DENY" in w or "DISABLED" in w]
    if lockout and not acknowledge_risk:
        raise SecurityError(
            "Refusing firewall change with lockout risk without "
            "explicit acknowledgement: " + " ".join(lockout))
    nft_conf = Path(nft_conf)
    previous_exists = nft_conf.is_file()
    previous = _read(nft_conf) if previous_exists else None
    sys_state = _load_json(sys_state_path, {})
    sys_state["firewall_previous"] = {"exists": previous_exists,
                                      "content": previous}
    sys_state["firewall_applied"] = {"at": _now_iso(), "config": cfg}
    rendered = render_nftables(cfg)
    nft_conf.parent.mkdir(parents=True, exist_ok=True)
    tmp = nft_conf.with_suffix(".tmp-dayo")
    tmp.write_text(rendered)
    rc, _out, err = runner(["nft", "-c", "-f", str(tmp)])
    if rc != 0:
        tmp.unlink(missing_ok=True)
        raise SecurityError(f"nft syntax check failed: "
                            f"{(err or '').strip()[:300]}")
    os.replace(tmp, nft_conf)
    # Persist rollback data only once the new file is in place.
    sys_state_path.parent.mkdir(parents=True, exist_ok=True)
    Path(sys_state_path).write_text(json.dumps(sys_state, indent=2) + "\n")
    rc, _out, err = runner(["nft", "-f", str(nft_conf)])
    if rc != 0:
        # Roll the file back so a reboot does not load broken rules.
        if previous_exists:
            nft_conf.write_text(previous)
            runner(["nft", "-f", str(nft_conf)])
        else:
            nft_conf.unlink(missing_ok=True)
        raise SecurityError(f"Applying nftables ruleset failed: "
                            f"{(err or '').strip()[:300]} "
                            "(previous configuration restored)")
    runner(["systemctl", "enable", "nftables"])
    return {"applied": True, "warnings": warnings,
            "previous_exists": previous_exists}


def _restore_firewall_internal(nft_conf, sys_state_path, runner):
    sys_state = _load_json(sys_state_path, {})
    previous = sys_state.get("firewall_previous")
    if not previous:
        raise SecurityError("No recorded previous firewall configuration "
                            "to restore.")
    nft_conf = Path(nft_conf)
    if previous.get("exists") and previous.get("content") is not None:
        nft_conf.write_text(previous["content"])
        rc, _out, err = runner(["nft", "-f", str(nft_conf)])
        if rc != 0:
            raise SecurityError(f"Restoring previous ruleset failed: "
                                f"{(err or '').strip()[:300]}")
    else:
        nft_conf.unlink(missing_ok=True)
        runner(["nft", "flush", "ruleset"])
    sys_state.pop("firewall_previous", None)
    sys_state.pop("firewall_applied", None)
    Path(sys_state_path).write_text(json.dumps(sys_state, indent=2) + "\n")
    return {"restored": True}


def apply_firewall(cfg=None, confirm=False, acknowledge_risk=False,
                   runner=_run):
    """Unprivileged entry: validate, warn, then pkexec the internal mode."""
    _require_confirm(confirm, "applying firewall configuration")
    cfg = cfg if cfg is not None else load_desired_firewall()
    validate_firewall_config(cfg)
    warnings = firewall_warnings(cfg)
    lockout = [w for w in warnings if "DENY" in w or "DISABLED" in w]
    if lockout and not acknowledge_risk:
        raise SecurityError(
            "This firewall change carries lockout risk and needs "
            "explicit acknowledgement:\n- " + "\n- ".join(lockout))
    # Hand the desired config to the privileged helper via a temp file.
    import tempfile
    fd, tmp_name = tempfile.mkstemp(prefix="dayo-fw-", suffix=".json")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as fh:
            json.dump(cfg, fh)
        args = ["pkexec", "dayo-security", "--internal-firewall-apply",
                tmp_name]
        if acknowledge_risk:
            args.append("--acknowledge-risk")
        rc, out, err = runner(args)
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
    if rc != 0:
        raise SecurityError(f"Applying firewall failed: "
                            f"{(err or out or '').strip()[:400]}")
    save_desired_firewall(cfg)
    record_event("firewall-applied",
                 f"inbound={cfg['inbound_policy']} "
                 f"outbound={cfg['outbound_policy']} "
                 f"rules={len(cfg.get('rules', []))}",
                 {"acknowledged_risk": acknowledge_risk})
    return {"applied": True, "warnings": warnings}


def restore_firewall(confirm=False, runner=_run):
    _require_confirm(confirm, "restoring previous firewall configuration")
    rc, out, err = runner(["pkexec", "dayo-security",
                           "--internal-firewall-restore"])
    if rc != 0:
        raise SecurityError(f"Restoring firewall failed: "
                            f"{(err or out or '').strip()[:400]}")
    record_event("firewall-restored", "Previous configuration restored")
    return {"restored": True}


def firewall_status(runner=_run):
    binary = _which("nft")
    if not binary:
        return {"state": UNSUPPORTED,
                "detail": "nftables is not installed on this system.",
                "binary": None, "service_active": None,
                "rules_loaded": None}
    rc, out, err = runner(["systemctl", "is-active", "nftables"])
    active = (rc == 0 and out.strip() == "active")
    rc2, rules, _err2 = runner(["nft", "list", "ruleset"])
    loaded = rc2 == 0
    dayo_table = "dayo_filter" in (rules or "")
    if active and loaded:
        state = ENABLED
        detail = ("nftables service active; Dayo table loaded." if dayo_table
                  else "nftables active with a non-Dayo ruleset loaded.")
    elif loaded:
        state = DEGRADED
        detail = ("Rules are loaded but the nftables unit is not "
                  "reported active (may not survive reboot).")
    else:
        state = DISABLED
        detail = "No nftables ruleset is currently loaded."
    return {"state": state, "detail": detail, "binary": binary,
            "service_active": active, "rules_loaded": loaded,
            "dayo_table": dayo_table}


# --------------------------------------------------------------------------- #
# Malware protection: ClamAV on-demand + quarantine (never auto-delete)
# --------------------------------------------------------------------------- #
def clamav_status(runner=_run):
    scanner = _which("clamdscan") or _which("clamscan")
    freshclam = _which("freshclam")
    db_dir = Path(os.environ.get("DAYO_SECURITY_CLAMAV_DB",
                                 "/var/lib/clamav"))
    newest = None
    try:
        candidates = [p for p in db_dir.iterdir()
                      if p.suffix.lower() in (".cvd", ".cld", ".hdb",
                                               ".ldb")]
    except OSError:
        candidates = []
    for cand in candidates:
        try:
            mtime = cand.stat().st_mtime
        except OSError:
            continue
        if newest is None or mtime > newest:
            newest = mtime
    if scanner:
        state = ENABLED if newest else DEGRADED
    else:
        state = UNSUPPORTED
    age_days = None
    if newest:
        age_days = (datetime.now(timezone.utc).timestamp() - newest) / 86400
    return {
        "state": state,
        "scanner": scanner, "freshclam": freshclam,
        "signature_db_installed": newest is not None,
        "signature_age_days": age_days,
        "signature_stale": bool(age_days is not None and age_days > 7),
        "detail": ("ClamAV scanner present." if scanner else
                   "ClamAV is not installed (install clamav + "
                   "clamav-freshclam from the App Center for "
                   "on-demand scanning). No real-time protection "
                   "is provided or claimed."),
        "note": "On-demand scanning only. Antivirus scanning does "
                "not guarantee complete malware protection.",
    }


def parse_clam_output(text):
    """Parse real clamscan output: '<path>: <VirusName> FOUND'."""
    detections = []
    for line in text.splitlines():
        line = line.strip()
        if not line.endswith("FOUND"):
            continue
        body = line[:-len("FOUND")].rstrip()
        path, sep, virus = body.rpartition(": ")
        if not sep:
            continue
        detections.append({"path": path.strip(),
                           "virus": virus.strip() or "unknown"})
    return detections


def scan_paths(paths, runner=_run, timeout=900):
    """On-demand scan. Never deletes or quarantines by itself."""
    scanner = _which("clamdscan") or _which("clamscan")
    if not scanner:
        raise SecurityError("ClamAV scanner not found. Install "
                            "clamav from the App Center first.")
    # Validate user-supplied paths (no shell involved anywhere).
    clean_paths = []
    for raw in paths:
        if not raw or "\n" in raw or "\x00" in raw:
            raise SecurityError(f"Invalid scan path: {raw!r}")
        clean_paths.append(str(raw))
    base = [scanner]
    detections = []
    errors = []
    for target in clean_paths:
        args = list(base)
        if Path(target).is_dir():
            args.append("-r")
        args.append(target)
        rc, out, err = runner(args, timeout=timeout)
        found = parse_clam_output(out or "")
        detections.extend(found)
        if rc == 2:
            errors.append({"path": target,
                           "error": (err or out).strip()[:300]})
        elif rc not in (0, 1):
            errors.append({"path": target,
                           "error": f"scanner exit {rc}: "
                                    f"{(err or '').strip()[:200]}"})
    record_event("clam-scan",
                 f"paths={len(clean_paths)} detections={len(detections)}",
                 {"detections": detections[:20]})
    return {"scanned_paths": clean_paths, "detections": detections,
            "errors": errors,
            "note": "Detected files were NOT deleted or moved. Use "
                    "quarantine explicitly if you want them isolated."}


def quarantine_dir():
    return security_data_dir() / "quarantine"


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def quarantine_file(path, confirm=False, virus=None):
    _require_confirm(confirm, f"quarantining {path}")
    src = Path(path)
    if not src.is_file():
        raise SecurityError(f"Not a regular file: {path}")
    qid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + \
        f"-{os.getpid()}"
    dest_dir = quarantine_dir() / qid
    dest_dir.mkdir(parents=True, exist_ok=False)
    dest = dest_dir / src.name
    shutil.move(str(src), str(dest))
    meta = {"id": qid, "original_path": str(src), "virus": virus,
            "quarantined_at": _now_iso(), "size_bytes": dest.stat().st_size,
            "sha256": _sha256(dest)}
    (dest_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    record_event("quarantine", f"{src} -> {qid}", meta)
    return meta


def list_quarantine():
    base = quarantine_dir()
    out = []
    try:
        entries = sorted(base.iterdir()) if base.is_dir() else []
    except OSError:
        entries = []
    for entry in entries:
        meta = _load_json(entry / "meta.json", {})
        if meta:
            out.append(meta)
    return out


def restore_quarantined(qid, confirm=False):
    _require_confirm(confirm, f"restoring quarantined item {qid}")
    entries = {m["id"]: m for m in list_quarantine()}
    meta = entries.get(qid)
    if not meta:
        raise SecurityError(f"Unknown quarantine id {qid!r}")
    src = quarantine_dir() / qid / Path(meta["original_path"]).name
    dest = Path(meta["original_path"])
    if dest.exists():
        raise SecurityError(
            f"Refusing to overwrite existing file at {dest}. "
            "Move it aside first, then restore.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    shutil.rmtree(quarantine_dir() / qid, ignore_errors=True)
    record_event("quarantine-restore", f"{qid} -> {dest}", meta)
    return {"restored_to": str(dest)}


def remove_quarantined(qid, confirm=False):
    """The ONLY deletion path for detected files — explicit + confirmed."""
    _require_confirm(confirm, f"permanently deleting quarantined item {qid}")
    entries = {m["id"]: m for m in list_quarantine()}
    meta = entries.get(qid)
    if not meta:
        raise SecurityError(f"Unknown quarantine id {qid!r}")
    shutil.rmtree(quarantine_dir() / qid)
    record_event("quarantine-remove", f"{qid} ({meta.get('original_path')})",
                 meta)
    return {"removed": qid}


# --------------------------------------------------------------------------- #
# Applications: Flatpak permissions + sandbox status
# --------------------------------------------------------------------------- #
def _parse_flatpak_permissions(text):
    sections = {}
    current = None
    for line in text.splitlines():
        line = line.rstrip()
        if line.startswith("[") and line.endswith("]"):
            current = line.strip("[]")
            sections[current] = {}
            continue
        if current and "=" in line:
            key, _, value = line.partition("=")
            sections[current][key.strip()] = value.strip()
    return sections


def flatpak_apps(runner=_run):
    if not _which("flatpak"):
        return {"state": UNSUPPORTED, "apps": [],
                "detail": "Flatpak is not installed."}
    rc, out, err = runner(["flatpak", "list", "--app",
                           "--columns=application,name,version"])
    if rc != 0:
        return {"state": DEGRADED, "apps": [],
                "detail": f"flatpak list failed: {(err or '').strip()[:200]}"}
    apps = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 1 or not parts[0].strip():
            continue
        app_id = parts[0].strip()
        perms = {}
        rc2, pout, _perr = runner(["flatpak", "info",
                                   "--show-permissions", app_id])
        if rc2 == 0:
            perms = _parse_flatpak_permissions(pout or "")
        shared = perms.get("Context", {}).get("shared", "")
        shared_list = [s for s in shared.split(";") if s]
        apps.append({
            "id": app_id,
            "name": parts[1].strip() if len(parts) > 1 else app_id,
            "version": parts[2].strip() if len(parts) > 2 else None,
            "sandbox": "flatpak (bubblewrap sandbox)",
            "network": "network" in shared_list,
            "permissions": perms,
        })
    return {"state": ENABLED if apps else UNKNOWN, "apps": apps,
            "detail": f"{len(apps)} Flatpak applications enumerated."}


def flatpak_set_network(app_id, allowed, confirm=False, runner=_run):
    _require_confirm(
        confirm,
        f"{'allowing' if allowed else 'revoking'} network for {app_id}")
    if not re.match(r"^[A-Za-z0-9_.\-]+$", app_id or ""):
        raise SecurityError(f"Invalid application id {app_id!r}")
    if not _which("flatpak"):
        raise SecurityError("Flatpak is not installed.")
    verb = "--share=network" if allowed else "--noshare=network"
    rc, _out, err = runner(["flatpak", "override", verb, app_id])
    if rc != 0:
        raise SecurityError(f"flatpak override failed: "
                            f"{(err or '').strip()[:300]}")
    record_event("flatpak-permission",
                 f"{app_id} network={'allowed' if allowed else 'revoked'}")
    return {"app_id": app_id, "network": allowed}


def apparmor_status(runner=_run, sys_root_path=None):
    root = Path(sys_root_path) if sys_root_path else sys_root()
    enabled_file = root / "module" / "apparmor" / "parameters" / "enabled"
    text = _read(enabled_file)
    if text is not None:
        on = text.strip().upper().startswith("Y")
        return {"state": ENABLED if on else DISABLED,
                "detail": (f"AppArmor kernel parameter enabled={text.strip()}"
                           if on else "AppArmor module present but disabled."),
                "loaded_profiles": None}
    if _which("aa-status"):
        rc, out, _err = runner(["aa-status"])
        if rc == 0:
            m = re.search(r"(\d+) profiles are loaded", out or "")
            return {"state": ENABLED,
                    "detail": "aa-status reports AppArmor loaded.",
                    "loaded_profiles": int(m.group(1)) if m else None}
    return {"state": UNSUPPORTED,
            "detail": "AppArmor sysfs/aa-status not available on this "
                      "system (Debian ships it via the installer/base; "
                      "unsupported only if truly absent).",
            "loaded_profiles": None}


def selinux_status(runner=_run):
    if not _which("getenforce"):
        return {"state": UNSUPPORTED,
                "detail": "SELinux tooling not present. Debian's MAC "
                          "framework is AppArmor; SELinux is not "
                          "supported by this distribution."}
    rc, out, _err = runner(["getenforce"])
    mode = (out or "").strip()
    return {"state": ENABLED if mode.lower() == "enforcing" else DEGRADED,
            "detail": f"getenforce: {mode or 'unknown'}"}


def runtime_isolation_status():
    out = {"flatpak": flatpak_apps()["state"],
           "apparmor": apparmor_status()["state"],
           "selinux": selinux_status()["state"]}
    compat = _compat()
    if compat is not None:
        try:
            out["wine"] = compat.windows_status().get("state", UNKNOWN)
            out["waydroid"] = compat.android_status().get("state", UNKNOWN)
        except Exception:
            out.setdefault("wine", UNKNOWN)
    out["note"] = ("Native .deb applications run unsandboxed unless "
                   "their package ships AppArmor profiles; Flatpak "
                   "apps run in bubblewrap sandboxes. Compat runtimes "
                   "(Wine/Waydroid/Darling) are detected, never "
                   "modified, by the Security Center.")
    return out


# --------------------------------------------------------------------------- #
# Accounts & login security (never reads /etc/shadow)
# --------------------------------------------------------------------------- #
def parse_passwd(text):
    users = []
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) < 7:
            continue
        try:
            uid = int(parts[2])
        except ValueError:
            continue
        shell = parts[6]
        interactive_shell = shell.endswith(("/bash", "/sh", "/zsh",
                                            "/fish")) \
            and "nologin" not in shell
        kind = ("root" if uid == 0 else
                "user" if uid >= 1000 and uid != 65534
                and interactive_shell else "system")
        users.append({"name": parts[0], "uid": uid,
                      "gid": parts[3], "gecos": parts[4],
                      "home": parts[5], "shell": parts[6],
                      "kind": kind})
    return users


def parse_group(text):
    groups = {}
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) < 4:
            continue
        groups[parts[0]] = [m for m in parts[3].split(",") if m]
    return groups


def account_overview(etc=None):
    root = Path(etc) if etc else etc_root()
    users = parse_passwd(_read(root / "passwd", "") or "")
    groups = parse_group(_read(root / "group", "") or "")
    admin_groups = [g for g in ("sudo", "wheel", "adm")
                    if groups.get(g)]
    sudoers_dir = root / "sudoers.d"
    sudoers_files = []
    try:
        if sudoers_dir.is_dir():
            sudoers_files = sorted(p.name for p in sudoers_dir.iterdir()
                                   if p.is_file())
    except OSError:
        pass
    # NOTE: /etc/shadow is never opened — no password material here.
    return {
        "users": users,
        "interactive_users": [u for u in users if u["kind"] == "user"],
        "admin_group_members": {
            g: groups.get(g, []) for g in admin_groups},
        "sudoers_d_files": sudoers_files,
        "note": "Review /etc/sudoers.d filenames; contents are not "
                "displayed. Password hashes are never read.",
    }


def parse_last_output(text, limit=20):
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[0] in ("wtmp", "btmp"):
            continue
        rows.append({"user": parts[0],
                     "tty": parts[1] if len(parts) > 1 else "",
                     "host": parts[2] if len(parts) > 2 else "",
                     "raw_when": " ".join(parts[3:6])})
        if len(rows) >= limit:
            break
    return rows


def login_history(runner=_run):
    result = {"state": UNKNOWN, "logins": [], "failed": [],
              "detail": ""}
    if not _which("last"):
        result["state"] = UNSUPPORTED
        result["detail"] = "`last` not available."
        return result
    rc, out, _err = runner(["last", "-n", "20"])
    if rc == 0:
        result["logins"] = parse_last_output(out or "")
        result["state"] = ENABLED
    else:
        result["detail"] = "wtmp not readable from this context."
    if _which("lastb"):
        rc2, out2, _err2 = runner(["lastb", "-n", "20"])
        if rc2 == 0:
            result["failed"] = parse_last_output(out2 or "")
    return result


def active_sessions(runner=_run):
    if not _which("loginctl"):
        return {"state": UNSUPPORTED, "sessions": []}
    rc, out, _err = runner(["loginctl", "list-sessions", "--no-legend"])
    if rc != 0:
        return {"state": UNKNOWN, "sessions": []}
    sessions = []
    for line in (out or "").splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        sessions.append({"session": parts[0], "uid": parts[1],
                         "user": parts[2], "seat": parts[3],
                         "type": parts[4] if len(parts) > 4 else ""})
    return {"state": ENABLED, "sessions": sessions}


def password_policy(etc=None):
    root = Path(etc) if etc else etc_root()
    defs = {}
    for line in (_read(root / "login.defs", "") or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("PASS_"):
            defs[parts[0]] = parts[1]
    common_auth = _read(root / "pam.d" / "common-auth", "") or ""
    return {
        "login_defs": defs,
        "faillock_present": "pam_faillock" in common_auth,
        "pwquality_config_present": (root / "security"
                                     / "pwquality.conf").is_file(),
        "note": "Policy values only — no password material is read.",
    }


def screen_lock_status(config_home_path=None):
    base = Path(config_home_path) if config_home_path else config_home()
    entry = _parse_ini(base / "kscreenlockerrc")
    daemon = entry.get("Daemon", {})
    autolock = daemon.get("Autolock", "").lower() == "true"
    timeout = daemon.get("Timeout")
    return {"state": ENABLED if autolock else DISABLED,
            "detail": (f"KDE screen lock auto-locks after "
                       f"{timeout} min." if autolock and timeout
                       else "KDE screen lock configured." if autolock
                       else "KDE screen lock not auto-locking "
                            "(kscreenlockerrc Autolock != true).")}


def autologin_status(etc=None):
    root = Path(etc) if etc else etc_root()
    for candidate in (root / "sddm.conf",
                      root / "sddm" / "sddm.conf"):
        entry = _parse_ini(candidate)
        user = entry.get("Autologin", {}).get("User", "")
        if user:
            return {"state": WARNING,
                    "detail": f"SDDM autologin is enabled for "
                              f"{user} — anyone with physical access "
                              "reaches the desktop without a password."}
    return {"state": ENABLED,
            "detail": "No SDDM autologin user configured."}


def _parse_ini(path):
    import configparser
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    try:
        parser.read(str(path))
    except Exception:
        return {}
    return {section: dict(parser[section])
            for section in parser.sections()}


# --------------------------------------------------------------------------- #
# Disk encryption detection + guidance (never enables silently)
# --------------------------------------------------------------------------- #
def parse_lsblk(text):
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 3 or parts[0] == "NAME":
            continue
        rows.append({"name": parts[0], "type": parts[1],
                     "fstype": parts[2]})
    return rows


def parse_crypttab(text):
    names = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(line.split()[0])
    return names


def encryption_info(runner=_run, etc=None, proc=None):
    root_etc = Path(etc) if etc else etc_root()
    proc_root_path = Path(proc) if proc else proc_root()
    crypttab = parse_crypttab(_read(root_etc / "crypttab", "") or "")
    devices = []
    rc, out, _err = runner(["lsblk", "-o", "NAME,TYPE,FSTYPE",
                            "--noheadings"])
    if rc == 0:
        devices = [d for d in parse_lsblk(out or "")
                   if d["type"] == "crypt" or d["fstype"] == "crypto_LUKS"]
    root_encrypted = None
    mounts = _read(proc_root_path / "mounts", "") or ""
    for line in mounts.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "/":
            root_encrypted = parts[0].startswith("/dev/mapper/")
            break
    encrypted = bool(devices or crypttab or root_encrypted)
    return {
        "state": ENABLED if encrypted else DISABLED,
        "crypt_devices": devices,
        "crypttab_entries": crypttab,
        "root_on_mapper": root_encrypted,
        "detail": ("LUKS/dm-crypt device(s) detected." if encrypted
                   else "No LUKS device detected. The current "
                        "installation is NOT encrypted (this is "
                        "reported plainly, never dressed up)."),
        "guidance": "To encrypt: install Dayo with the Calamares "
                    "encryption option (LUKS) on a verified backup, "
                    "or encrypt new volumes with cryptsetup. Store "
                    "any recovery key offline — Dayo never stores "
                    "recovery keys. Existing installs are never "
                    "converted in place by this tool.",
    }


# --------------------------------------------------------------------------- #
# Privacy: real controls only
# --------------------------------------------------------------------------- #
def privacy_devices():
    snd = Path("/dev/snd")
    mic = snd.exists() and any(snd.iterdir()) if snd.exists() else False
    try:
        mic = bool(list((Path("/proc/asound")).glob("card*"))) or mic
    except OSError:
        pass
    cameras = []
    try:
        cameras = sorted(p.name for p in Path("/dev").glob("video*"))
    except OSError:
        pass
    return {"microphone_present": bool(mic),
            "cameras": cameras}


def pactl_mic_muted(runner=_run):
    if not _which("pactl"):
        return {"state": UNSUPPORTED,
                "detail": "pactl not installed (pulseaudio-utils). "
                          "Microphone mute cannot be enforced from "
                          "here; PipeWire portal permissions per "
                          "Flatpak app are shown in Apps & Permissions."}
    rc, out, _err = runner(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"])
    if rc != 0:
        return {"state": UNKNOWN, "detail": "pactl query failed."}
    muted = "Mute: yes" in (out or "")
    return {"state": ENABLED, "muted": muted,
            "detail": f"Default source currently "
                      f"{'muted' if muted else 'live'}."}


def pactl_set_mic_mute(muted, confirm=False, runner=_run):
    _require_confirm(confirm,
                     f"{'muting' if muted else 'unmuting'} the microphone")
    if not _which("pactl"):
        raise SecurityError("pactl is not installed; cannot enforce "
                            "microphone mute.")
    rc, _out, err = runner(["pactl", "set-source-mute",
                            "@DEFAULT_SOURCE@", "1" if muted else "0"])
    if rc != 0:
        raise SecurityError(f"pactl failed: {(err or '').strip()[:200]}")
    record_event("privacy", f"microphone {'muted' if muted else 'unmuted'} "
                            "(session/runtime enforcement via PipeWire)")
    return {"muted": muted}


def telemetry_status(runner=_run, etc=None):
    root = Path(etc) if etc else etc_root()
    rc, out, _err = runner(["dpkg-query", "-W", "-f=${Status}",
                            "popularity-contest"])
    installed = rc == 0 and "install ok installed" in (out or "")
    if not installed:
        return {"state": ENABLED, "participating": False,
                "detail": "popularity-contest is not installed — no "
                          "usage telemetry is sent by this package."}
    conf = _read(root / "popularity-contest.conf", "") or ""
    participate = None
    for line in conf.splitlines():
        if line.strip().startswith("PARTICIPATE="):
            participate = line.split("=", 1)[1].strip().strip("'\"")
    return {"state": (DISABLED if participate in ("no", "false")
                      else WARNING),
            "participating": participate not in ("no", "false"),
            "detail": (f"popularity-contest PARTICIPATE={participate!r}"
                       if participate else
                       "popularity-contest installed; no explicit "
                       "PARTICIPATE setting found."),
            "remedy": "Disable with: dayo-security privacy "
                      "telemetry-off --yes (sets PARTICIPATE=no)."}


def geoclue_status(runner=_run):
    rc, out, _err = runner(["dpkg-query", "-W", "-f=${Status}",
                            "geoclue-2.0"])
    installed = rc == 0 and "install ok installed" in (out or "x")
    if not installed:
        return {"state": ENABLED,
                "detail": "GNOME location service (geoclue) not "
                          "installed; apps have no OS location "
                          "provider to query on this system."}
    rc2, out2, _e = runner(["systemctl", "is-active", "geoclue"])
    active = rc2 == 0 and (out2 or "").strip() == "active"
    return {"state": DISABLED if not active else WARNING,
            "detail": (f"geoclue installed and {'active' if active else 'inactive'}; "
                       "per-app location permission is controlled "
                       "by xdg-desktop-portal, not toggled here "
                       "because the portal cannot be driven "
                       "reliably from this tool.")}


# --------------------------------------------------------------------------- #
# Network protection: listening sockets, DNS (factual, never alarmist)
# --------------------------------------------------------------------------- #
def _decode_ipv4(hexip):
    raw = bytes.fromhex(hexip)
    return ".".join(str(b) for b in reversed(raw[:4]))


def _decode_ipv6(hexip):
    import ipaddress as ipmod
    padded = hexip.ljust(32, "0")
    groups = []
    for i in range(0, 32, 8):
        chunk = padded[i:i + 8]
        # each 32-bit word is little-endian in /proc/net/tcp6
        word = bytes.fromhex(chunk)
        groups.append(word[::-1])
    return str(ipmod.IPv6Address(b"".join(groups)))


def parse_proc_net(text, ipv6=False):
    rows = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 10:
            continue
        local = parts[1]
        if ":" not in local:
            continue
        hexip, hexport = local.rsplit(":", 1)
        try:
            port = int(hexport, 16)
            addr = _decode_ipv6(hexip) if ipv6 else _decode_ipv4(hexip)
            state = int(parts[3], 16)
            inode = int(parts[9])
        except (ValueError, IndexError):
            continue
        rows.append({"address": addr, "port": port, "state": state,
                     "inode": inode})
    return rows


def _process_for_inodes(inodes, proc):
    proc = Path(proc)
    wanted = {str(i) for i in inodes}
    owners = {}
    try:
        pids = [p for p in proc.iterdir() if p.name.isdigit()]
    except OSError:
        return owners
    for pid_dir in pids:
        fd_dir = pid_dir / "fd"
        try:
            fds = list(fd_dir.iterdir())
        except OSError:
            continue
        for fd in fds:
            try:
                target = os.readlink(fd)
            except OSError:
                continue
            m = re.match(r"socket:\[(\d+)\]", target or "")
            if m and m.group(1) in wanted:
                comm = (_read(pid_dir / "comm", "") or "").strip()
                owners[int(m.group(1))] = {
                    "pid": int(pid_dir.name), "process": comm or "?"}
                wanted.discard(m.group(1))
        if not wanted:
            break
    return owners


def listening_ports(proc=None):
    root = Path(proc) if proc else proc_root()
    entries = []
    for fname, v6 in (("tcp", False), ("tcp6", True),
                      ("udp", False), ("udp6", True)):
        text = _read(root / "net" / fname, "") or ""
        for row in parse_proc_net(text, ipv6=v6):
            if fname.startswith("tcp") and row["state"] != 0x0A:
                continue  # TCP listen state only
            entries.append({"protocol": fname, **row})
    owners = _process_for_inodes([e["inode"] for e in entries], root)
    for entry in entries:
        owner = owners.get(entry["inode"]) or {}
        entry["pid"] = owner.get("pid")
        entry["process"] = owner.get("process")
        entry["world_reachable"] = entry["address"] in (
            "0.0.0.0", "::")
    entries.sort(key=lambda e: (e["protocol"], e["port"]))
    return entries


def connection_summary(proc=None):
    root = Path(proc) if proc else proc_root()
    established = 0
    remotes = {}
    for fname, v6 in (("tcp", False), ("tcp6", True)):
        text = _read(root / "net" / fname, "") or ""
        for line in text.splitlines()[1:]:
            parts = line.split()
            if len(parts) < 4:
                continue
            try:
                state = int(parts[3], 16)
            except ValueError:
                continue
            if state == 0x01:
                established += 1
                hexip, hexport = parts[2].rsplit(":", 1)
                try:
                    addr = (_decode_ipv6(hexip) if v6
                            else _decode_ipv4(hexip))
                    label = f"{addr}:{int(hexport, 16)}"
                except ValueError:
                    label = parts[2]
                remotes[label] = remotes.get(label, 0) + 1
    return {"established_count": established,
            "remote_endpoints": remotes}


def dns_status(etc=None):
    root = Path(etc) if etc else etc_root()
    text = _read(root / "resolv.conf", "") or ""
    servers = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "nameserver":
            servers.append(parts[1])
    stub = servers == ["127.0.0.53"]
    return {"nameservers": servers,
            "systemd_resolved_stub": stub,
            "detail": ("systemd-resolved local stub (127.0.0.53) in "
                       "use." if stub else
                       f"{len(servers)} resolver(s) configured "
                       "directly in /etc/resolv.conf.")}


def network_interfaces_simple(sys_root_path=None):
    root = Path(sys_root_path) if sys_root_path else sys_root()
    base = root / "class" / "net"
    out = []
    try:
        names = sorted(p.name for p in base.iterdir())
    except OSError:
        names = []
    for name in names:
        entry = base / name
        operstate = (_read(entry / "operstate", "") or "").strip()
        addr = (_read(entry / "address", "") or "").strip()
        out.append({"name": name, "state": operstate or None,
                    "mac": addr or None})
    return out


# --------------------------------------------------------------------------- #
# System integrity
# --------------------------------------------------------------------------- #
def secure_boot_status(runner=_run, sys_root_path=None):
    if _which("mokutil"):
        rc, out, _err = runner(["mokutil", "--sb-state"])
        if rc == 0:
            text = (out or "").lower()
            if "enabled" in text:
                return {"state": ENABLED,
                        "detail": "Secure Boot enabled (mokutil)."}
            if "disabled" in text:
                return {"state": DISABLED,
                        "detail": "Secure Boot is present but DISABLED "
                                  "(mokutil)."}
    root = Path(sys_root_path) if sys_root_path else sys_root()
    efivars = root / "firmware" / "efi" / "efivars"
    candidate = (efivars
                 / "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c")
    if not candidate.is_file():
        return {"state": UNSUPPORTED,
                "detail": "No EFI SecureBoot variable visible "
                          "(legacy BIOS boot or non-EFI environment)."}
    try:
        data = candidate.read_bytes()
    except OSError as exc:
        return {"state": UNKNOWN, "detail": f"efivar unreadable: {exc}"}
    if len(data) < 5:
        return {"state": UNKNOWN, "detail": "efivar too short to parse."}
    value = data[4]
    # The variable may need a kernel read via efivars; a readable value
    # byte of 0/1 is authoritative.
    if value == 1:
        return {"state": ENABLED,
                "detail": "Secure Boot enabled (EFI variable)."}
    if value == 0:
        return {"state": DISABLED,
                "detail": "Secure Boot variable present but 0 "
                          "(disabled in firmware)."}
    return {"state": UNKNOWN,
            "detail": f"Unusual SecureBoot efivar value {value}."}


def module_signing_status(sys_root_path=None, proc=None):
    root = Path(sys_root_path) if sys_root_path else sys_root()
    proc_path = Path(proc) if proc else proc_root()
    enforce = (_read(proc_path / "sys" / "kernel"
                     / "module_sig_enforce", "") or "").strip()
    sig_state = (ENABLED if enforce == "1" else
                 WARNING if enforce == "0" else UNKNOWN)
    if enforce == "":
        sig_detail = "module_sig_enforce not exposed by this kernel."
    elif enforce == "1":
        sig_detail = "Kernel requires valid module signatures."
    else:
        sig_detail = ("module_sig_enforce=0: unsigned modules may "
                      "load (Debian default; not changed by Dayo).")
    lockdown_text = (_read(root / "kernel" / "security" / "lockdown",
                           "") or "").strip()
    lockdown = None
    if "[" in lockdown_text and "]" in lockdown_text:
        lockdown = lockdown_text.split("[", 1)[1].split("]", 1)[0]
    return {"state": sig_state, "detail": sig_detail,
            "enforce_value": enforce or None,
            "lockdown": lockdown}


def _scan_trusted_yes(apt_root):
    """Raw factual scan: any repository configured with trusted=yes."""
    findings = []
    root = Path(apt_root)
    candidates = []
    if (root / "sources.list").is_file():
        candidates.append(root / "sources.list")
    sources_dir = root / "sources.list.d"
    if sources_dir.is_dir():
        candidates += sorted(p for p in sources_dir.iterdir()
                             if p.suffix in (".list", ".sources"))
    for path in candidates:
        text = _read(path, "") or ""
        if "trusted=yes" in text.replace(" ", "") or \
                re.search(r"(?im)^\s*Trusted:\s*yes", text):
            findings.append({"file": str(path),
                             "issue": "trusted=yes disables signature "
                                      "verification for this repository"})
    return findings


def repository_integrity(apt_root="/etc/apt"):
    ac = _appcenter()
    repos = []
    if ac is not None:
        try:
            repos = ac.list_repositories(apt_root) or []
        except Exception:
            repos = []
    trusted = _scan_trusted_yes(apt_root)
    return {
        "state": WARNING if trusted else ENABLED,
        "repositories": repos,
        "trusted_yes_findings": trusted,
        "detail": (f"{len(trusted)} repository(ies) disable signature "
                   "verification (trusted=yes)." if trusted else
                   f"{len(repos)} repositories enumerated; none uses "
                   "trusted=yes." if repos else
                   "No repositories enumerated (App Center engine "
                   "unavailable or no sources found)."),
    }


_CRITICAL_EXPECTED = {
    "/etc/shadow": {"max_mode": 0o640, "label": "password hashes"},
    "/etc/gshadow": {"max_mode": 0o640, "label": "group hashes"},
    "/etc/sudoers": {"max_mode": 0o440, "label": "sudo policy"},
}


def critical_file_modes(root="/"):
    """Stat-only permission report (contents are never read)."""
    report = []
    base = Path(root)
    for rel, expected in _CRITICAL_EXPECTED.items():
        path = base / rel.lstrip("/")
        try:
            st = path.stat()
        except OSError:
            report.append({"path": rel, "present": False,
                           "ok": None, "detail": "not present"})
            continue
        mode = statmod.S_IMODE(st.st_mode)
        ok = (mode & ~expected["max_mode"]) == 0
        report.append({
            "path": rel, "present": True, "mode": oct(mode),
            "owner_uid": st.st_uid, "ok": bool(ok),
            "detail": (f"{expected['label']}: mode {oct(mode)} within "
                       f"expected {oct(expected['max_mode'])}."
                       if ok else
                       f"{expected['label']}: mode {oct(mode)} is more "
                       f"permissive than {oct(expected['max_mode'])}."),
        })
    return report


def world_writable_sample(root="/etc", max_entries=4000):
    """Bounded sample of world-writable files under /etc (report only)."""
    findings = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            scanned += 1
            if scanned > max_entries:
                return findings
            path = Path(dirpath) / name
            try:
                st = path.lstat()
            except OSError:
                continue
            if statmod.S_ISLNK(st.st_mode):
                continue
            if statmod.S_IMODE(st.st_mode) & 0o002:
                findings.append(str(path))
        dirnames[:] = [d for d in dirnames
                       if not Path(dirpath, d).is_symlink()]
    return findings


# --------------------------------------------------------------------------- #
# Security updates (Phase 11 engine reuse) + vulnerability info
# --------------------------------------------------------------------------- #
def security_updates():
    upd = _updates()
    if upd is None:
        return {"state": UNSUPPORTED, "security_pending": [],
                "security_count": None,
                "detail": "Dayo Update Center engine (dayoos-updates) "
                          "is not available."}
    try:
        summary = upd.check_updates()
    except Exception as exc:
        return {"state": UNKNOWN, "security_pending": [],
                "security_count": None,
                "detail": f"Update check failed: {exc}"}
    apt_list = summary.get("apt") or []
    pending = [u for u in apt_list if u.get("security")]
    return {
        "state": ATTENTION if pending else ENABLED,
        "security_pending": pending,
        "security_count": len(pending),
        "apt_count": summary.get("apt_count"),
        "checked_at": summary.get("checked_at"),
        "detail": (f"{len(pending)} security update(s) available "
                   f"(classified by source archive via Update Center)."
                   if pending else
                   "No security updates pending per the last "
                   "Update Center check."),
    }


# --------------------------------------------------------------------------- #
# Assessment (§13: transparent states, no invented score)
# --------------------------------------------------------------------------- #
def _control(cid, label, state, detail, recommendation=""):
    return {"id": cid, "label": label, "state": state,
            "detail": detail, "recommendation": recommendation}


def assess(runner=_run):
    controls = []

    fw = firewall_status(runner)
    controls.append(_control(
        "firewall", "Firewall (nftables)", fw["state"], fw["detail"],
        "" if fw["state"] == ENABLED else
        "Enable the Dayo nftables ruleset in the Firewall tab."))

    upd = security_updates()
    controls.append(_control(
        "security-updates", "Security updates", upd["state"],
        upd["detail"],
        "Open Dayo Update Center to install pending security "
        "updates." if upd["state"] == ATTENTION else ""))

    enc = encryption_info(runner)
    controls.append(_control(
        "disk-encryption", "Disk encryption (LUKS)", enc["state"],
        enc["detail"],
        "" if enc["state"] == ENABLED else
        "Consider installing with LUKS encryption; Dayo never "
        "converts an existing install silently."))

    sb = secure_boot_status(runner)
    controls.append(_control(
        "secure-boot", "Secure Boot", sb["state"], sb["detail"],
        "Enable Secure Boot in firmware to use the signed shim "
        "chain." if sb["state"] == DISABLED else ""))

    aa = apparmor_status(runner)
    controls.append(_control("apparmor", "AppArmor (MAC)",
                             aa["state"], aa["detail"]))

    se = selinux_status(runner)
    controls.append(_control("selinux", "SELinux", se["state"],
                             se["detail"]))

    clam = clamav_status(runner)
    clam_state = clam["state"]
    if clam.get("signature_stale"):
        clam_state = WARNING
    clam_detail = clam.get("detail", "")
    if clam.get("signature_stale"):
        age = clam.get("signature_age_days")
        clam_detail += (f" Signature DB age {age:.0f} days (stale)."
                        if age is not None else " Signature DB stale.")
    controls.append(_control(
        "antivirus", "Antivirus signatures (ClamAV)", clam_state,
        clam_detail,
        "Update signatures with FreshClam before relying on scans."
        if clam_state != ENABLED else ""))

    lock = screen_lock_status()
    controls.append(_control("screen-lock", "Screen lock", lock["state"],
                             lock["detail"]))

    auto = autologin_status()
    controls.append(_control("autologin", "Automatic login",
                             auto["state"], auto["detail"]))

    mods = module_signing_status()
    controls.append(_control("module-signing", "Kernel module signing",
                             mods["state"], mods["detail"]))

    repos = repository_integrity()
    controls.append(_control("package-signing", "Package signatures",
                             repos["state"], repos["detail"],
                             "Remove trusted=yes from the flagged "
                             "repository." if repos["state"] == WARNING
                             else ""))

    compat = _compat()
    if compat is not None:
        try:
            wst = compat.windows_status()
            controls.append(_control(
                "wine-runtime", "Windows runtime (Wine)",
                wst.get("state", UNKNOWN),
                wst.get("detail", "See Compatibility Center.")))
        except Exception:
            pass
    return controls


def overview(runner=_run):
    return {
        "controls": assess(runner),
        "firewall": firewall_status(runner),
        "at": _now_iso(),
        "note": "No numeric security score is shown: controls have "
                "different weights on different systems, so a single "
                "number would be invented precision. Each row states "
                "its evidence.",
    }


# --------------------------------------------------------------------------- #
# Logs (§12: real sources, redacted, capped)
# --------------------------------------------------------------------------- #
_REDACT = re.compile(r"(?i)\b(password|passwd|secret|token|api[_-]?key)"
                     r"\b\s*[:=]?\s*\S*")


def redact_line(line):
    return _REDACT.sub(lambda m: f"{m.group(1)}=[redacted]", line)


def parse_dpkg_log(text, limit=30):
    events = []
    for line in text.splitlines():
        # dpkg.log format: "<date> <time> <action> <pkg:arch> <version>"
        parts = line.split()
        if len(parts) >= 4 and parts[2] in ("install", "upgrade",
                                            "remove", "purge"):
            events.append({"when": f"{parts[0]} {parts[1]}",
                           "action": parts[2], "package": parts[3],
                           "version": parts[4] if len(parts) > 4 else ""})
    return events[-limit:]


def journal_events(source="auth", lines=50, runner=_run):
    queries = {
        "auth": ["journalctl", "--no-pager", "-n", str(lines),
                 "--since", "14 days ago",
                 "-u", "sshd", "-u", "sshd.service",
                 "-u", "sudo", "-u", "polkit", "-u", "sddm"],
        "firewall": ["journalctl", "--no-pager", "-n", str(lines),
                     "--since", "30 days ago",
                     "-u", "nftables"],
        "system": ["journalctl", "--no-pager", "-n", str(lines),
                   "-p", "warning"],
    }
    args = queries.get(source) or queries["system"]
    if not _which("journalctl"):
        return {"state": UNSUPPORTED, "events": [],
                "detail": "journalctl not available."}
    rc, out, err = runner(args)
    if rc != 0:
        return {"state": UNKNOWN, "events": [],
                "detail": f"journal query failed: {(err or '').strip()[:200]}"}
    events = [redact_line(l) for l in (out or "").splitlines() if l.strip()]
    return {"state": ENABLED, "events": events[-lines:]}


def security_logs(source="history", runner=_run):
    if source == "history":
        return {"state": ENABLED, "events": read_history(),
                "detail": "Dayo Security Center action history "
                          "(this user's actions and detections)."}
    if source == "packages":
        text = _read("/var/log/dpkg.log", "") or ""
        return {"state": ENABLED if text else UNKNOWN,
                "events": parse_dpkg_log(text),
                "detail": "/var/log/dpkg.log package events."}
    return journal_events(source, runner=runner)


# --------------------------------------------------------------------------- #
# Notifications (§16) — deduped transitions only
# --------------------------------------------------------------------------- #
def check_notifications(runner=_run, notifier=None):
    """Emit desktop notifications only when a watched state CHANGES."""
    fw = firewall_status(runner)
    clam = clamav_status(runner)
    state = load_user_state()
    last = state.get("last_notified", {})
    current = {
        "firewall": fw["state"],
        "clam_stale": bool(clam.get("signature_stale")),
        "clam_missing": clam["state"] == UNSUPPORTED,
    }
    messages = []
    if current["firewall"] == DISABLED and last.get("firewall") != DISABLED:
        messages.append(("Dayo Security Center",
                         "The nftables firewall is currently DISABLED. "
                         "Open Security Center → Firewall to re-enable."))
    if current["clam_stale"] and not last.get("clam_stale"):
        messages.append(("Dayo Security Center",
                         "ClamAV signature database is stale (>7 days). "
                         "Update signatures before relying on scans."))
    notifications = []
    for title, body in messages:
        if notifier is not None:
            notifier(title, body)
        elif _which("notify-send"):
            runner(["notify-send", "-a", "Dayo Security Center",
                    title, body])
        notifications.append({"title": title, "body": body})
    state["last_notified"] = current
    save_user_state(state)
    return {"notified": notifications,
            "states": current}


# --------------------------------------------------------------------------- #
# Security configuration backup (§15, Phase 6 reuse)
# --------------------------------------------------------------------------- #
def security_backup(confirm=False, runner=_run):
    """Config backup of firewall/apt security-relevant files.

    System-scope backup needs root: when unprivileged this invokes
    `pkexec dayo-security backup --yes` (the CLI re-entry does the
    direct backup). Existing backups are never overwritten (the
    backup engine versions destinations).
    """
    _require_confirm(confirm, "backing up security configuration")
    backup = _backup()
    if backup is None:
        raise SecurityError("Dayo Backup engine (dayoos-backup) is "
                            "not available.")
    if not _is_root():
        rc, out, err = runner(["pkexec", "dayo-security", "backup",
                               "--yes"])
        if rc != 0:
            raise SecurityError(
                f"Privileged backup failed: {(err or out or '').strip()[:300]}")
        record_event("security-backup", "via pkexec")
        return {"backup": "DayoBackups (see Backup Manager)",
                "via": "pkexec"}
    sources = [str(nft_conf_path()), "/etc/nftables",
               "/etc/apt/sources.list.d", "/etc/dayoos"]
    dest = str(Path.home() / "DayoBackups")
    manifest = backup.create_backup(
        sources, dest, backup_type="config", scope="system",
        label="security-configuration")
    record_event("security-backup", "direct (root)")
    return {"backup": dest,
            "manifest_id": manifest.get("id")
            if isinstance(manifest, dict) else None,
            "note": "Restore with Dayo Backup Manager. Existing "
                    "backups were not overwritten."}
