"""Virtual disk management via qemu-img (Phase 29 §11).

Create/info/resize/convert/check of disk images.
Formats are whatever qemu-img supports on this host
(qcow2/raw/vmdk/vhdx/vhd/vdi are the portable set —
capability is reported from the actual tool, never
assumed beyond qcow2/raw). Existing files are never
overwritten without explicit confirmation.
"""

import json
from pathlib import Path

from . import audit, config as _cfg, proc as _proc
from .vms import DISK_FORMATS

EXTENSIONS = {
    "qcow2": ".qcow2", "raw": ".img", "vmdk": ".vmdk",
    "vhdx": ".vhdx", "vhd": ".vhd", "vdi": ".vdi",
}


class DiskError(Exception):
    pass


def _qemu_img(runner=None):
    tool = _proc.which("qemu-img")
    if not tool and runner is None:
        raise DiskError(
            "qemu-img not installed (App Center: "
            "qemu-utils) — disk operations unavailable")
    return tool or "qemu-img"


def supported_formats(runner=None):
    """Ask the real qemu-img which drivers exist."""
    tool = _qemu_img(runner)
    if runner is None and not tool:
        return {"formats": [], "detail": "no qemu-img"}
    try:
        rc, out, err = _proc.run(
            [tool, "create", "--help"], timeout=30,
            runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    text = out + err
    found = []
    for fmt in DISK_FORMATS:
        if fmt in text:
            found.append(fmt)
    return {"formats": found,
            "detail": "drivers listed by qemu-img"
            if found else
            "could not enumerate drivers; qcow2/raw "
            "assumed from qemu-img presence"}


def create_disk(path, size_gib, fmt="qcow2",
                runner=None, overwrite=False):
    if fmt not in DISK_FORMATS:
        raise DiskError(
            f"unsupported format {fmt!r} (choose: "
            f"{', '.join(DISK_FORMATS)})")
    try:
        size = int(size_gib)
    except (TypeError, ValueError) as exc:
        raise DiskError("size_gib must be an integer") \
            from exc
    if not (1 <= size <= 65536):
        raise DiskError("size_gib must be 1..65536")
    target = Path(path)
    if target.exists() and not overwrite:
        raise DiskError(
            f"refusing to overwrite existing disk: "
            f"{target}")
    tool = _qemu_img(runner)
    target.parent.mkdir(parents=True, exist_ok=True)
    argv = [tool, "create", "-f", fmt, str(target),
            f"{size}G"]
    try:
        rc, out, err = _proc.run(argv, timeout=180,
                                 runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    if rc != 0:
        raise DiskError(
            f"qemu-img create failed: "
            f"{(err or out).strip()[:300]}")
    audit.record("disk.create", str(target),
                 format=fmt, size_gib=size)
    return {"created": True, "path": str(target),
            "format": fmt, "size_gib": size,
            "output": (out or "").strip()[:300]}


def disk_info(path, runner=None):
    target = Path(path)
    if not target.is_file():
        raise DiskError(f"disk image missing: {path}")
    tool = _qemu_img(runner)
    try:
        rc, out, err = _proc.run(
            [tool, "info", "--output=json",
             str(target)], timeout=60, runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    if rc != 0:
        raise DiskError(
            f"qemu-img info failed: "
            f"{(err or out).strip()[:300]}")
    try:
        info = json.loads(out)
    except ValueError:
        info = {"raw_output": out[:500]}
    return {"path": str(target), "info": info,
            "size_bytes": target.stat().st_size}


def resize_disk(path, size_gib, runner=None,
                confirm=False):
    if not confirm:
        raise DiskError(
            "resizing a disk requires explicit "
            "confirmation (shrinking can corrupt guest "
            "filesystems)")
    if not Path(path).is_file():
        raise DiskError(f"disk image missing: {path}")
    tool = _qemu_img(runner)
    argv = [tool, "resize", str(path), f"{size_gib}G"]
    try:
        rc, out, err = _proc.run(argv, timeout=300,
                                 runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    if rc != 0:
        raise DiskError(
            f"resize failed: {(err or out)[:300]}")
    audit.record("disk.resize", str(path),
                 size_gib=size_gib)
    return {"resized": True, "path": str(path),
            "size_gib": size_gib}


def convert_disk(src, dst, fmt="qcow2", runner=None,
                 overwrite=False):
    if fmt not in DISK_FORMATS:
        raise DiskError(f"unsupported format {fmt!r}")
    if not Path(src).is_file():
        raise DiskError(f"source missing: {src}")
    if Path(dst).exists() and not overwrite:
        raise DiskError(
            f"refusing to overwrite: {dst}")
    tool = _qemu_img(runner)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    argv = [tool, "convert", "-O", fmt, str(src),
            str(dst)]
    try:
        rc, out, err = _proc.run(argv, timeout=3600,
                                 runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    if rc != 0:
        raise DiskError(
            f"convert failed: {(err or out)[:300]}")
    audit.record("disk.convert", str(src), dst=str(dst))
    return {"converted": True, "src": str(src),
            "dst": str(dst), "format": fmt}


def check_disk(path, runner=None):
    if not Path(path).is_file():
        raise DiskError(f"disk image missing: {path}")
    tool = _qemu_img(runner)
    try:
        rc, out, err = _proc.run(
            [tool, "check", str(path)], timeout=600,
            runner=runner)
    except _proc.ProcError as exc:
        raise DiskError(str(exc)) from exc
    return {"path": str(path), "ok": rc == 0,
            "output": ((out + err).strip()[:600])}


def list_unused_disks():
    """Disks in our pool not referenced by any VM."""
    from . import vms as _vms
    referenced = set()
    try:
        for row in _vms.list_local()["machines"]:
            if row.get("disk_path"):
                referenced.add(
                    str(Path(row["disk_path"]).resolve()))
    except Exception:  # noqa: BLE001
        pass
    pool = _cfg.disks_dir()
    unused = []
    if pool.is_dir():
        for entry in sorted(pool.iterdir()):
            if entry.is_file() and \
                    str(entry.resolve()) not in referenced:
                unused.append({
                    "path": str(entry),
                    "size_bytes": entry.stat().st_size})
    return {"unused": unused, "count": len(unused),
            "pool": str(pool)}
