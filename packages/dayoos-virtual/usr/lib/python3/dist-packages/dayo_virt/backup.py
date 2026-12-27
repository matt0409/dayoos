"""Backup & recovery integration (Phase 29 §16).

VM/container configurations back up through the Phase 6
`dayo_backup` engine when importable (labelled by
source); whole disk images are copied with an explicit
size warning and SHA-256 verification either way.
Existing backups are never silently overwritten.
Restore re-defines a VM from its backed-up XML (a
confirmation-gated action in `vms`).
"""

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

from . import audit, config as _cfg, vms as _vms


class BackupVirtError(Exception):
    pass


def _backup_engine():
    try:
        import importlib
        return importlib.import_module(
            "dayo_backup.engine")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-backup" \
            / "usr" / "lib" / "python3" \
            / "dist-packages"
        if (cand / "dayo_backup").is_dir():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    "dayo_backup.engine")
            except Exception:  # noqa: BLE001
                return None
    return None


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024),
                          b""):
            digest.update(chunk)
    return digest.hexdigest()


def _manifest(dest, kind, name, files):
    return {
        "format": "dayo-virt-backup", "version": 1,
        "kind": kind, "name": name,
        "created": time.strftime(
            "%Y-%m-%dT%H:%M:%S%z", time.gmtime()),
        "files": files, "dest": str(dest),
    }


def backup_vm(name, dest_dir, include_disk=False,
              confirm_large=False):
    """Back up a VM definition (+ optionally its disk).

    Delegates file-set backup to Phase 6 when present;
    otherwise writes a verified local manifest copy.
    Disk inclusion needs confirm_large because images
    are usually the largest files on the system.
    """
    spec = _vms.load_spec(name)
    mdir = _vms.machine_dir(name)
    dest = Path(dest_dir)
    if dest.exists() and any(dest.iterdir()):
        raise BackupVirtError(
            f"destination already contains a backup: "
            f"{dest} — refusing to overwrite")
    disk_path = spec.get("disk_path")
    disk_size = Path(disk_path).stat().st_size \
        if disk_path and Path(disk_path).is_file() \
        else 0
    if include_disk and disk_size > 1024 ** 3 \
            and not confirm_large:
        raise BackupVirtError(
            f"full VM disk backup is "
            f"{disk_size / 1024 ** 3:.1f} GiB — review "
            f"the storage requirement and pass "
            f"confirm_large=True")
    dest.mkdir(parents=True, exist_ok=False)
    engine = _backup_engine()
    sources = [str(mdir / "vm.json"),
               str(mdir / "domain.xml")]
    files = {}
    via = "local"
    if engine is not None:
        try:
            engine.create_backup(
                sources, str(dest),
                backup_type="config",
                label=f"dayo-vm:{name}")
            via = "dayo-backup (Phase 6)"
        except Exception:  # noqa: BLE001
            via = "local (Phase 6 failed, see docs)"
    if via.startswith("local"):
        for src in sources:
            target = dest / Path(src).name
            shutil.copy2(src, target)
    for src in sources:
        copied = dest / Path(src).name
        if copied.is_file():
            files[Path(src).name] = sha256_file(copied)
    if include_disk and disk_path:
        target = dest / Path(disk_path).name
        shutil.copy2(disk_path, target)
        files[target.name] = sha256_file(target)
    manifest = _manifest(dest, "vm", name, files)
    (dest / "dayo-virt-backup.json").write_text(
        json.dumps(manifest, indent=2) + "\n")
    audit.record("backup.vm", name, via=via,
                 include_disk=bool(include_disk))
    return {"backup": str(dest), "kind": "vm",
            "name": name, "via": via,
            "files": files,
            "disk_size_bytes": disk_size,
            "manifest": str(dest
                            / "dayo-virt-backup.json")}


def backup_container(name, dest_dir):
    from . import containers as _ct
    spec = _ct.load_spec(name)
    dest = Path(dest_dir)
    if dest.exists() and any(dest.iterdir()):
        raise BackupVirtError(
            f"destination already contains a backup: "
            f"{dest} — refusing to overwrite")
    dest.mkdir(parents=True, exist_ok=False)
    target = dest / f"container-{name}.json"
    target.write_text(json.dumps(spec, indent=2)
                      + "\n")
    files = {target.name: sha256_file(target)}
    manifest = _manifest(dest, "container", name,
                         files)
    (dest / "dayo-virt-backup.json").write_text(
        json.dumps(manifest, indent=2) + "\n")
    audit.record("backup.container", name)
    return {"backup": str(dest), "kind": "container",
            "name": name, "via": "local",
            "files": files,
            "warning": "container data volumes are "
                       "not included — export them "
                       "separately if needed"}


def verify_backup(dest_dir):
    dest = Path(dest_dir)
    manifest_path = dest / "dayo-virt-backup.json"
    if not manifest_path.is_file():
        raise BackupVirtError(
            f"no dayo-virt-backup.json in {dest_dir}")
    manifest = json.loads(manifest_path.read_text())
    checks = []
    ok_all = True
    for fname, expected in manifest.get(
            "files", {}).items():
        target = dest / fname
        if not target.is_file():
            checks.append({"file": fname,
                           "ok": False,
                           "detail": "missing"})
            ok_all = False
            continue
        actual = sha256_file(target)
        good = actual == expected
        ok_all = ok_all and good
        checks.append({"file": fname, "ok": good,
                       "detail": "sha256 match"
                       if good else "SHA256 MISMATCH"})
    return {"verified": ok_all, "checks": checks,
            "kind": manifest.get("kind"),
            "name": manifest.get("name")}


def restore_vm_plan(dest_dir):
    """What restore would do — execution stays in vms."""
    dest = Path(dest_dir)
    check = verify_backup(dest)
    manifest = json.loads(
        (dest / "dayo-virt-backup.json").read_text())
    return {
        "verified": check["verified"],
        "plan": ["verify_backup=pass"
                 if check["verified"]
                 else "verify_backup=FAIL",
                 "virsh define <backed-up domain.xml>",
                 "start the VM explicitly when ready"],
        "name": manifest.get("name"),
        "kind": manifest.get("kind"),
        "note": "restore only defines the domain; "
                "starting is a separate, confirmed "
                "user action",
    }
