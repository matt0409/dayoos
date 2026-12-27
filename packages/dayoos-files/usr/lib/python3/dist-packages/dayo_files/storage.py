"""Storage reporting & analyzer (§4/§7/§8).

Volumes from os.statvfs (real kernel numbers), devices
from lsblk JSON joined with /proc/mounts, usage walks
that measure the actual tree (errors counted, never
fatal). Duplicate detection groups by size then hashes
candidates — it reports, never deletes. Cleanup
candidates are preview-only: trash + thumbnail caches +
known per-app cache dirs under the user's own home;
system caches are listed as *plan-only* (need admin).
"""

import hashlib
import json
import os
import time
from pathlib import Path

from . import proc as _proc

GiB = 1024 ** 3


class StorageError(Exception):
    pass


def volume_info(mountpoint):
    mp = Path(mountpoint)
    try:
        st = os.statvfs(mp)
    except OSError as exc:
        raise StorageError(
            f"cannot statvfs {mountpoint}: {exc}") from exc
    total = st.f_blocks * st.f_frsize
    free = st.f_bfree * st.f_frsize
    avail = st.f_bavail * st.f_frsize
    used = total - free
    return {
        "mountpoint": str(mp), "total_bytes": total,
        "used_bytes": used, "available_bytes": avail,
        "free_bytes": free,
        "used_percent": round(100 * used / total, 1)
        if total else None,
        "block_size": st.f_frsize,
        "inode_total": st.f_files, "inode_free": st.f_favail,
    }


def mounts(proc_mounts=None):
    path = Path(proc_mounts) if proc_mounts else \
        Path("/proc/mounts")
    out = []
    try:
        lines = path.read_text(errors="ignore").splitlines()
    except OSError:
        return out
    seen = set()
    for line in lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        source, point, fstype = parts[0], parts[1], parts[2]
        if point in seen:
            continue
        seen.add(point)
        out.append({"source": source, "mountpoint": point,
                    "fstype": fstype,
                    "options": parts[3] if len(parts) > 3
                    else ""})
    return out


def volumes(proc_mounts=None):
    out = []
    for mount in mounts(proc_mounts):
        try:
            info = volume_info(mount["mountpoint"])
        except StorageError:
            continue
        out.append({**mount, **info})
    return out


def low_space_warnings(volumes_list=None, threshold_pct=10,
                       min_free_bytes=200 * 1024 * 1024):
    out = []
    for vol in (volumes_list if volumes_list is not None
                else volumes()):
        pct = vol.get("used_percent")
        free = vol.get("available_bytes") or 0
        if (pct is not None and pct >= 100 - threshold_pct
                and free < max(min_free_bytes,
                               vol["total_bytes"]
                               * threshold_pct / 100)):
            out.append({
                "mountpoint": vol["mountpoint"],
                "used_percent": pct,
                "available_bytes": free,
                "warning": "low disk space — free space "
                           "before large installs/backups",
            })
    return out


def devices(runner=None):
    """lsblk JSON joined with mounts. No invented data."""
    tool = _proc.which("lsblk")
    if not tool and runner is None:
        return {"available": False, "devices": [],
                "detail": "lsblk (util-linux) not present"}
    argv = [tool or "lsblk", "-J", "-o",
            "NAME,SIZE,TYPE,MODEL,VENDOR,SERIAL,TRAN,RM,"
            "ROTA,MOUNTPOINTS,FSTYPE,LABEL,UUID"]
    try:
        rc, out, err = _proc.run(argv, timeout=20,
                                 runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "devices": [],
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "devices": [],
                "detail": f"lsblk failed: {err.strip()[:200]}"}
    try:
        data = json.loads(out)
    except ValueError:
        return {"available": False, "devices": [],
                "detail": "lsblk output unparsable"}
    flat = []

    def _walk(nodes, parent=None):
        for node in nodes or []:
            flat.append({
                "name": node.get("name"),
                "size": node.get("size"),
                "type": node.get("type"),
                "model": node.get("model"),
                "vendor": node.get("vendor"),
                "serial": node.get("serial"),
                "transport": node.get("tran"),
                "removable": bool(node.get("rm")),
                "rotational": node.get("rota"),
                "mountpoints": [m for m in
                                (node.get("mountpoints")
                                 or []) if m],
                "fstype": node.get("fstype"),
                "label": node.get("label"),
                "uuid": node.get("uuid"),
                "parent": parent,
            })
            _walk(node.get("children"), node.get("name"))
    _walk(data.get("blockdevices"))
    return {"available": True, "devices": flat,
            "mounts": mounts()}


def disk_usage_tree(root, max_depth=3):
    """du-style apparent sizes; unreadable entries counted."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise StorageError(f"not a directory: {root}")
    rows, errors = [], 0

    def _size(path):
        nonlocal errors
        total = 0
        for dirpath, dirnames, filenames in os.walk(path):
            for name in filenames:
                full = Path(dirpath, name)
                try:
                    if not full.is_symlink():
                        total += full.stat().st_size
                except OSError:
                    errors += 1
        return total

    base_depth = len(root_path.parts)
    for entry in sorted(root_path.iterdir()):
        try:
            if entry.is_dir() and not entry.is_symlink():
                size = _size(entry)
                count = sum(len(f) for _d, _dn, f in
                            os.walk(entry))
            elif entry.is_file():
                size = entry.stat().st_size
                count = 1
            else:
                continue
        except OSError:
            errors += 1
            continue
        rows.append({"path": str(entry),
                     "size_bytes": size, "files": count,
                     "is_dir": entry.is_dir()})
    rows.sort(key=lambda r: r["size_bytes"], reverse=True)
    return {"root": str(root_path), "entries": rows,
            "total_bytes": sum(r["size_bytes"]
                               for r in rows),
            "errors": errors, "max_depth_note":
            "top-level breakdown (depth parameter kept "
            "for API compatibility)"}


def largest_files(root, limit=20, min_size=0):
    out = []
    errors = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath, name)
            try:
                if full.is_symlink():
                    continue
                size = full.stat().st_size
            except OSError:
                errors += 1
                continue
            if size >= min_size:
                out.append({"path": str(full),
                            "size_bytes": size})
    out.sort(key=lambda r: r["size_bytes"], reverse=True)
    return {"files": out[:limit], "errors": errors,
            "scanned_root": str(root)}


def sha256_file(path, chunk=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def find_duplicates(root):
    """Size-group then SHA-256. Reports; deletes nothing."""
    by_size = {}
    errors = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath, name)
            try:
                if full.is_symlink():
                    continue
                size = full.stat().st_size
            except OSError:
                errors += 1
                continue
            if size > 0:
                by_size.setdefault(size, []).append(full)
    groups = []
    wasted = 0
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = {}
        for p in paths:
            try:
                by_hash.setdefault(
                    sha256_file(p), []).append(p)
            except OSError:
                errors += 1
        for digest, dupes in by_hash.items():
            if len(dupes) >= 2:
                wasted += size * (len(dupes) - 1)
                groups.append({
                    "size_bytes": size,
                    "sha256": digest,
                    "files": [str(p) for p in dupes],
                    "count": len(dupes),
                    "reclaimable_bytes":
                        size * (len(dupes) - 1),
                })
    groups.sort(key=lambda g: g["reclaimable_bytes"],
                reverse=True)
    return {"groups": groups, "wasted_bytes": wasted,
            "errors": errors,
            "note": "duplicates verified by SHA-256; "
                    "nothing was deleted"}


def old_files(root, older_than_days=365, now=None):
    cutoff = (now or time.time()) - older_than_days * 86400
    out, errors = [], 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath, name)
            try:
                if full.is_symlink():
                    continue
                st = full.stat()
            except OSError:
                errors += 1
                continue
            if st.st_mtime < cutoff:
                out.append({"path": str(full),
                            "size_bytes": st.st_size,
                            "mtime": st.st_mtime})
    out.sort(key=lambda r: r["mtime"])
    return {"files": out, "errors": errors,
            "older_than_days": older_than_days}


CACHE_CANDIDATES = [
    ("~/.cache/thumbnails", "thumbnail cache (safe)"),
    ("~/.cache/fontconfig", "font cache (safe)"),
    ("~/.cache/mesa_shader_cache", "shader cache (safe)"),
    ("~/.cache/pip", "pip HTTP cache"),
    ("~/.cache/npm", "npm cache"),
]


def cleanup_candidates(home=None):
    """Preview-only inventory. Nothing is deleted here,
    and personal documents are never candidates."""
    from . import ops
    base = Path(home) if home else Path.home()
    candidates = []
    trash = ops.list_trash(home=str(base))
    if trash["items"]:
        candidates.append({
            "id": "trash", "label": "Trash contents",
            "path": trash["trash_root"],
            "size_bytes": trash["total_bytes"],
            "kind": "trash",
            "deletable": True,
            "note": "permanent once emptied; restore "
                    "individual items first if unsure",
        })
    for rel, label in CACHE_CANDIDATES:
        path = Path(rel.replace("~", str(base)))
        if path.is_dir():
            size = ops.tree_size(path)
            candidates.append({
                "id": path.name, "label": label,
                "path": str(path), "size_bytes": size,
                "kind": "cache", "deletable": True,
                "note": "regenerates on next use",
            })
    apt_cache = Path("/var/cache/apt/archives")
    if apt_cache.is_dir():
        try:
            size = sum(p.stat().st_size for p in
                       apt_cache.glob("*.deb")
                       if p.is_file())
        except OSError:
            size = 0
        if size:
            candidates.append({
                "id": "apt-archives",
                "label": "APT package cache (.deb)",
                "path": str(apt_cache),
                "size_bytes": size, "kind": "system-cache",
                "deletable": False,
                "note": "system-wide; clean via "
                        "administrator `apt-get clean` "
                        "or Updates Center — Dayo File "
                        "Manager will not delete it "
                        "unprivileged",
            })
    total = sum(c["size_bytes"] for c in candidates
                if c["deletable"])
    return {"candidates": candidates,
            "reclaimable_bytes": total,
            "note": "preview only — select items and "
                    "confirm in the Cleanup Center; "
                    "personal documents are never "
                    "cleanup candidates"}
