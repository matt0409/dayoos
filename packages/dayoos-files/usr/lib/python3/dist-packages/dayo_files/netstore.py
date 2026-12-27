"""Network storage + cloud/backup visibility (§13/§14/§17).

Saved network locations are credential-free by
construction: URLs with passwords are rejected; only
host/path/kind are stored. Mounting needs system tools
(mount.cifs/nfs/sshfs/rclone/gio) + credentials entered
through those tools — Dayo builds *plans* and reports
status from /proc/mounts, it does not hold secrets.
Cloud status delegates to Phase 21's engine lazily;
backup visibility reads Phase 6 manifests and never
calls a backup "valid" beyond its recorded status.
"""

import re
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from . import audit, config as _cfg, ops, proc as _proc, storage as _storage

KINDS = ("smb", "nfs", "sftp", "webdav")


class NetStoreError(Exception):
    pass


def validate_location(kind, url):
    if kind not in KINDS:
        raise NetStoreError(
            f"unsupported kind {kind!r} "
            f"(choose: {', '.join(KINDS)})")
    text = str(url or "").strip()
    parsed = urlparse(text)
    if kind == "nfs":
        # nfs locations are host:/export (no scheme)
        if "://" in text:
            raise NetStoreError(
                "NFS locations are host:/export-path")
        if ":" not in text:
            raise NetStoreError(
                "NFS location must be host:/export-path")
        host, _, path = text.partition(":")
        if not host or not path.startswith("/"):
            raise NetStoreError(
                "NFS location must be host:/export-path")
        return {"kind": kind, "url": text, "host": host,
                "path": path}
    schemes = {"smb": {"smb", "cifs"},
               "sftp": {"sftp", "ssh"},
               "webdav": {"http", "https", "dav",
                          "davs"}}[kind]
    if parsed.scheme not in schemes or not parsed.hostname:
        raise NetStoreError(
            f"invalid {kind} URL {url!r}")
    if parsed.password:
        raise NetStoreError(
            "passwords are never stored by Dayo; save "
            "host/path only and enter credentials via "
            "the mount tool / plasma-nm")
    clean = urlunparse((parsed.scheme, parsed.netloc,
                        parsed.path, "", parsed.query,
                        ""))
    return {"kind": kind, "url": clean,
            "host": parsed.hostname,
            "path": parsed.path or "/"}


def add_location(name, kind, url, state=None):
    loc = validate_location(kind, url)
    state = state or _cfg.load_state()
    locations = list(state.get("network_locations") or [])
    locations = [l for l in locations
                 if l.get("name") != name]
    entry = {"name": str(name), **loc}
    locations.append(entry)
    state["network_locations"] = locations
    _cfg.save_state(state)
    audit.record("netstore.add", str(name),
                 kind=kind, host=loc["host"])
    return entry


def remove_location(name, confirm=False, state=None):
    if not confirm:
        raise NetStoreError(
            "removing a saved location requires "
            "explicit confirmation")
    state = state or _cfg.load_state()
    before = state.get("network_locations") or []
    state["network_locations"] = [
        l for l in before if l.get("name") != name]
    if len(state["network_locations"]) == len(before):
        raise NetStoreError(
            f"no saved location named {name!r}")
    _cfg.save_state(state)
    audit.record("netstore.remove", str(name))
    return {"removed": name}


def mount_plan(location, mountpoint):
    """Plan-only builders (tools+credentials external)."""
    kind, url = location["kind"], location["url"]
    mp = str(mountpoint)
    if kind == "nfs":
        return {"argv": ["mount", "-t", "nfs", url, mp],
                "executed": False,
                "tool_present": _proc.which("mount")
                is not None,
                "detail": "needs root + nfs-common; "
                          "Dayo does not run mount "
                          "unprivileged"}
    if kind == "smb":
        host_path = url.split("://", 1)[-1]
        return {"argv": ["mount", "-t", "cifs",
                         f"//{host_path}", mp,
                         "-o", "guest,uid=" +
                         str(_current_uid())],
                "executed": False,
                "tool_present":
                _proc.which("mount.cifs") is not None,
                "detail": "guest shown; protected "
                          "shares need credentials via "
                          "mount.cifs helper / plasma-nm "
                          "(Dayo stores none)"}
    if kind == "sftp":
        return {"argv": ["sshfs", url, mp],
                "executed": False,
                "tool_present":
                _proc.which("sshfs") is not None,
                "detail": "needs sshfs + your SSH key/"
                          "agent; Dayo holds no keys"}
    return {"argv": ["rclone", "mount", f"webdav:{url}",
                     mp],
            "executed": False,
            "tool_present": _proc.which("rclone")
            is not None,
            "detail": "WebDAV via rclone when present; "
                      "configure its remote (incl. "
                      "credentials) in rclone config, "
                      "never in Dayo"}


def _current_uid():
    import os
    return os.getuid() if hasattr(os, "getuid") else 1000


def location_status(state=None):
    state = state or _cfg.load_state()
    mounts = _storage.mounts()
    out = []
    for loc in state.get("network_locations") or []:
        host = loc.get("host", "")
        hit = next((m for m in mounts
                    if host and host in m["source"]), None)
        out.append({**loc,
                    "mounted_at": hit["mountpoint"]
                    if hit else None,
                    "mounted": bool(hit)})
    return {"locations": out,
            "detail": "status matched against live "
                      "/proc/mounts sources"}


def _lazy_engine(pkg, mod, dirname):
    try:
        import importlib
        module = importlib.import_module(f"{pkg}.{mod}")
        return module
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / dirname / "usr" / "lib" \
            / "python3" / "dist-packages"
        if (cand / pkg).is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    f"{pkg}.{mod}")
            except Exception:  # noqa: BLE001
                return None
    return None


def cloud_visibility():
    """Phase 21 status, delegated. Never uploads."""
    engine = _lazy_engine("dayo_cloud", "engine",
                          "dayoos-cloud")
    if engine is None or not hasattr(engine, "overview"):
        return {"available": False,
                "detail": "Dayo Cloud engine not "
                          "importable here; open Dayo "
                          "Cloud Manager for sync "
                          "status"}
    try:
        overview = engine.overview()
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"cloud status failed: {exc}"}
    return {"available": True,
            "via": "Phase 21 dayo_cloud",
            "summary_keys": sorted(
                overview.keys())[:20]
            if isinstance(overview, dict) else [],
            "detail": "full sync/conflict/queue state "
                      "lives in Dayo Cloud Manager; "
                      "Files shows this pointer only "
                      "and never uploads silently"}


def backup_visibility(dests=None):
    """Phase 6 backup destinations via manifest listing."""
    engine = _lazy_engine("dayo_backup", "engine",
                          "dayoos-backup")
    candidates = [Path(d) for d in dests] if dests \
        else [Path.home() / "Backups"]
    found = []
    for dest in candidates:
        if not dest.is_dir():
            continue
        entry = {"destination": str(dest),
                 "available": engine is not None}
        if engine is not None:
            try:
                backups = engine.list_backups(dest)
                entry["backups"] = [
                    {"id": b.get("id") or b.get(
                        "backup_id"),
                     "created_at": b.get("created_at"),
                     "status": b.get("status"),
                     "partial": b.get("partial")}
                    for b in backups]
                entry["complete_count"] = sum(
                    1 for b in backups
                    if b.get("status") == "complete"
                    and not b.get("partial"))
            except Exception as exc:  # noqa: BLE001
                entry["detail"] = f"listing failed: {exc}"
        try:
            entry["bytes"] = ops.tree_size(dest)
        except OSError:
            entry["bytes"] = None
        found.append(entry)
    return {"destinations": found,
            "detail": "validity = recorded manifest "
                      "status only; verify/restore in "
                      "Dayo Backup (never overwritten "
                      "without confirmation there)"}
