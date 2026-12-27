"""Cloud backup integration with Phase 6 (Phase 21, §6).

Two honest modes:
1. mounted-folder: a Phase 6 destination inside a mounted
   cloud folder (Nextcloud/rclone mount by the user). Dayo
   reports destination status + encryption honesty via the
   Backup Manager engine.
2. webdav-upload: upload a completed local backup directory
   to the configured WebDAV server via the provider.
   Integrity is re-verified with Phase 6's SHA-256 manifest
   check before upload; anything failing verification is
   NOT uploaded. Local copies are never deleted after
   upload.

Encryption: restic/borg are not bundled; Dayo does not
claim encrypted cloud backups it did not perform. The
status reports this plainly so users can choose restic
themselves for encrypted off-site copies.
"""

import shutil
from pathlib import Path

from . import audit, config as _cfg
from .providers import ProviderError, WebDAVProvider


def _backup_engine():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_backup import engine as backup  # noqa: PLC0415
    return backup


def destination_status(path):
    """Phase 6 destination facts + encryption honesty."""
    info = {"path": str(path)}
    try:
        engine = _backup_engine()
        info["backup"] = engine.destination_info(
            Path(path))
    except Exception as exc:  # noqa: BLE001
        info["backup_error"] = str(exc)
    info["restic_available"] = shutil.which("restic") is not None
    info["borg_available"] = shutil.which("borg") is not None
    info["encryption"] = (
        "restic/borg present — encrypted repositories "
        "possible (user-managed)"
        if info["restic_available"] or info["borg_available"]
        else "NOT configured by Dayo: plain file backups "
             "upload as-is. For encrypted cloud copies, "
             "install restic and back up to a restic "
             "repository (not bundled).")
    return info


def upload_backup(backup_dir, config=None, provider=None):
    """Verify (Phase 6 SHA-256) then upload via WebDAV.

    Refuses unverified backups. Never deletes the local
    copy afterwards."""
    cfg = config or _cfg.load_config()
    backup_cfg = cfg.get("backup") or {}
    engine = _backup_engine()
    try:
        report = engine.verify_backup(Path(backup_dir))
    except Exception as exc:  # noqa: BLE001 - BackupError etc.
        audit.record("backup.upload_refused",
                     f"verify error: {exc}",
                     backup=str(backup_dir))
        return {"uploaded": False, "verified": False,
                "failures": [],
                "detail": f"not a verifiable Dayo backup "
                          f"({exc}) — NOT uploaded"}
    failures = report.get("failures") or []
    if failures:
        audit.record("backup.upload_refused",
                     f"{len(failures)} failed files",
                     backup=str(backup_dir))
        return {"uploaded": False, "verified": False,
                "failures": failures[:10],
                "detail": "backup failed integrity "
                          "verification — NOT uploaded"}
    prov = provider
    if prov is None:
        from . import credentials as _creds
        password = _creds.get_token(
            "webdav:" + backup_cfg.get("webdav_username", "")) \
            or ""
        prov = WebDAVProvider(
            backup_cfg.get("webdav_url", ""),
            backup_cfg.get("webdav_username", ""), password)
    remote_base = (backup_cfg.get("remote_path")
                   or "dayo-backups").strip("/")
    name = Path(backup_dir).name
    uploaded = []
    try:
        for path in sorted(Path(backup_dir).rglob("*")):
            if not path.is_file():
                continue
            rel = str(path.relative_to(backup_dir))
            prov.write(f"{remote_base}/{name}/{rel}",
                       path.read_bytes())
            uploaded.append(rel)
    except ProviderError as exc:
        audit.record("backup.upload_failed", str(exc)[:200])
        return {"uploaded": False, "verified": True,
                "uploaded_count": len(uploaded),
                "error": str(exc)[:300],
                "detail": "upload interrupted mid-way; "
                          "local backup untouched"}
    audit.record("backup.uploaded",
                 f"{len(uploaded)} files", backup=name,
                 remote=f"{remote_base}/{name}")
    return {"uploaded": True, "verified": True,
            "uploaded_count": len(uploaded),
            "remote": f"{remote_base}/{name}",
            "detail": "verified backup uploaded; local "
                      "copy retained (never auto-deleted)"}


def status(config=None):
    cfg = config or _cfg.load_config()
    backup_cfg = cfg.get("backup") or {}
    tools = {
        "restic": shutil.which("restic") is not None,
        "borg": shutil.which("borg") is not None,
        "rclone": shutil.which("rclone") is not None,
    }
    return {
        "enabled": bool(backup_cfg.get("enabled")),
        "mode": backup_cfg.get("provider", "none"),
        "tools": tools,
        "detail": ("cloud backup off — enable in Cloud "
                   "Manager → Backup"
                   if not backup_cfg.get("enabled") else
                   "mode: " + str(backup_cfg.get("provider"))),
    }
