"""Support & Lifecycle Manager data for Dayo OS (Phase 19).

Only facts that are actually configured/measured are
exposed: Dayo version (surfaced in /etc/os-release and the
installed VERSION file), kernel, base distro, update
channel, snapshot capability, and the documented support
policy. No end-of-support dates are invented — the policy
in SUPPORT-LIFECYCLE.md states what Dayo commits to, and
the upstream distro's lifecycle is reported as upstream's.
"""

import platform
import re
from pathlib import Path


def _read_kv(path):
    out = {}
    try:
        for line in Path(path).read_text(
                errors="ignore").splitlines():
            if "=" in line:
                key, _, value = line.partition("=")
                out[key.strip()] = value.strip().strip('"')
    except OSError:
        pass
    return out


def os_release():
    return _read_kv("/etc/os-release")


def dayo_version(data_dir="/usr/share/dayoos/VERSION"):
    path = Path(data_dir)
    if path.is_file():
        text = path.read_text(errors="ignore").strip()
        if text:
            return text.splitlines()[0].strip()
    rel = os_release()
    version = rel.get("VERSION_ID") or ""
    if rel.get("NAME") == "Dayo OS" and version:
        return f"Dayo OS {version}"
    return "unknown (not a Dayo install or version file absent)"


def kernel_version(runner=None):
    version = platform.release()
    return {"version": version,
            "detail": f"running kernel {version}"}


BASE_DISTRO = {
    "debian": "Debian 13 (trixie) — primary base",
    "ubuntu": "Ubuntu 26.04 LTS (resolute) — spike only, "
              "not the default base",
}


def base_distro(release=None):
    rel = release if release is not None else os_release()
    os_id = (rel.get("ID") or "").lower()
    if "ubuntu" in os_id:
        return {"id": "ubuntu",
                "label": BASE_DISTRO["ubuntu"],
                "is_dayo_default": False}
    if "debian" in os_id:
        return {"id": "debian",
                "label": BASE_DISTRO["debian"],
                "is_dayo_default": True}
    return {"id": os_id or "unknown",
            "label": rel.get("PRETTY_NAME") or "unknown",
            "is_dayo_default": False}


def update_status():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_updates import engine as upd  # noqa: PLC0415
        overview = upd.overview()
        return {"available": True,
                "reboot_required": overview.get(
                    "reboot_required"),
                "last_successful_update": overview.get(
                    "last_successful_update"),
                "last_check": overview.get("last_check"),
                "channel": (overview.get("settings") or {})
                           .get("channel"),
                "settings": overview.get("settings")}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": str(exc)}


def snapshot_capability():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_updates import engine as upd  # noqa: PLC0415
        return upd.snapshot_capability()
    except Exception as exc:  # noqa: BLE001
        return {"supported": False,
                "detail": f"capability check unavailable: {exc}"}


def upgrade_eligibility():
    """Honest eligibility notes — no invented upgrade paths."""
    rel = os_release()
    base = base_distro(rel)
    notes = []
    if base["id"] == "debian":
        notes.append(
            "Next major Dayo releases track the next Debian "
            "stable; upgrade-in-place is tested per major "
            "release (see SUPPORT-LIFECYCLE.md).")
    elif base["id"] == "ubuntu":
        notes.append(
            "Ubuntu-based builds are experimental; upgrade "
            "paths are not guaranteed (see "
            "SUPPORT-LIFECYCLE.md).")
    else:
        notes.append(
            "Unknown base distro — upgrade eligibility "
            "cannot be determined.")
    snap = snapshot_capability()
    if not snap.get("supported"):
        notes.append(
            "Rollback: no Btrfs snapshots on this install — "
            "backups are the rollback mechanism "
            "(docs/UPDATE-RECOVERY.md).")
    return {"base": base, "notes": notes,
            "snapshot_capability": snap}


SUPPORT_POLICY = {
    "document": "docs/SUPPORT-LIFECYCLE.md",
    "summary": (
        "Dayo releases track Debian stable. Security fixes "
        "ship via the Update Center as upstream publishes "
        "them. Each major Dayo version is supported until "
        "the following major release is stable, plus 6 "
        "months of security fixes — see SUPPORT-LIFECYCLE.md "
        "for the binding text. No support dates are shown "
        "here beyond that policy."),
    "channels_exposed": [
        "Update Center (apt suites configured on this "
        "install)"],
    "never_invented": (
        "End-of-support dates, years-of-updates promises "
        "and channels that are not configured are never "
        "displayed."),
}


def overview(runner=None):
    rel = os_release()
    return {
        "dayo_version": dayo_version(),
        "os_release": rel,
        "kernel": kernel_version(runner=runner),
        "base_distro": base_distro(rel),
        "update_status": update_status(),
        "snapshot_capability": snapshot_capability(),
        "upgrade": upgrade_eligibility(),
        "support_policy": SUPPORT_POLICY,
        "architecture": platform.machine(),
        "detail": "All values read from this install; "
                  "nothing is assumed from the marketing "
                  "name of the release.",
    }
