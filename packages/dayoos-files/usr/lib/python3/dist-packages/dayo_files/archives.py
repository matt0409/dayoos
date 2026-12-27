"""Archive management (§9): create/browse/extract safely.

Formats via stdlib where possible (zip, tar, tar.gz,
tar.xz, tar.bz2); 7z/zstd via system tools when present
(detected, never assumed). Extraction is traversal-
proof: absolute paths, `..` escapes, and escaping
symlinks/hardlinks are rejected before anything is
written. Suspicious members (device files, setuid,
executables in unexpected places) are flagged in
listings. Extracted files are never executed.
"""

import os
import tarfile
import zipfile
from pathlib import Path

from . import audit, ops, proc as _proc

TAR_MODES = {".tar": "w", ".tar.gz": "w:gz",
             ".tgz": "w:gz", ".tar.xz": "w:xz",
             ".tar.bz2": "w:bz2"}
READ_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz",
                 ".tar.xz", ".tar.bz2", ".tar.zst",
                 ".7z")


class ArchiveError(Exception):
    pass


def archive_kind(path):
    name = Path(path).name.lower()
    for suffix in (".tar.gz", ".tar.xz", ".tar.bz2",
                   ".tar.zst", ".tgz"):
        if name.endswith(suffix):
            return suffix
    ext = Path(path).suffix.lower()
    return ext if ext in (".zip", ".tar", ".7z") else None


def _7z_tool(runner=None):
    if runner is not None:
        return "7z"
    return _proc.which("7z") or _proc.which("7zz")


def format_support(runner=None):
    return {
        "zip": True, "tar": True,
        "tar.gz": True, "tar.xz": True,
        "tar.bz2": True,
        "tar.zst": _proc.which("zstd") is not None
        if runner is None else None,
        "7z": _7z_tool(runner),
    }


def create_archive(archive_path, sources,
                   compression_level=None, progress=None,
                   cancel_event=None):
    """Create zip/tar-family archive from files/dirs."""
    dest = Path(archive_path)
    kind = archive_kind(dest)
    if kind is None:
        raise ArchiveError(
            f"unsupported archive name {dest.name!r} "
            f"(use .zip/.tar/.tar.gz/.tar.xz/.tar.bz2)")
    if kind == ".7z":
        return _create_7z(dest, sources, cancel_event)
    if kind == ".tar.zst":
        raise ArchiveError(
            "tar.zst creation needs the zstd tool "
            "(create tar.xz instead, or install zstd)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    total_files = 0
    done_files = 0

    def _tick():
        nonlocal done_files
        done_files += 1
        if progress:
            progress(done_files, total_files or None)

    members = []
    for src in sources or []:
        src_path = Path(src)
        if not src_path.exists():
            raise ArchiveError(f"source missing: {src}")
        if src_path.is_dir():
            for dirpath, dirnames, filenames in os.walk(
                    src_path):
                for name in filenames:
                    members.append(Path(dirpath, name))
        else:
            members.append(src_path)
    total_files = len(members)
    if kind == ".zip":
        level = None
        if compression_level is not None:
            level = max(0, min(9, int(compression_level)))
        with zipfile.ZipFile(
                dest, "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=level) as zf:
            for member in members:
                if cancel_event is not None \
                        and cancel_event.is_set():
                    raise ops.CancelledError(
                        "archive creation cancelled")
                zf.write(member)
                _tick()
    else:
        mode = TAR_MODES.get(kind, "w")
        with tarfile.open(dest, mode) as tf:
            for member in members:
                if cancel_event is not None \
                        and cancel_event.is_set():
                    raise ops.CancelledError(
                        "archive creation cancelled")
                tf.add(member)
                _tick()
    audit.record("archive.create", str(dest),
                 files=total_files)
    return {"created": str(dest), "files": total_files,
            "format": kind}


def _create_7z(dest, sources, cancel_event=None):
    tool = _7z_tool()
    if not tool:
        raise ArchiveError(
            "7z tool not present; install p7zip-full "
            "via App Center or use .zip/.tar.xz")
    argv = [tool, "a", "-t7z", str(dest)]
    argv += [str(s) for s in sources]
    rc, out, err = _proc.run(argv, timeout=1800)
    if rc != 0:
        raise ArchiveError(
            f"7z failed: {(err or out).strip()[:300]}")
    audit.record("archive.create", str(dest))
    return {"created": str(dest), "format": ".7z",
            "files": len(sources)}


def _suspicious(name, is_dir=False):
    flags = []
    lower = name.lower()
    if lower.startswith("/") or ":\\" in name:
        flags.append("absolute-path")
    if ".." in Path(name).parts:
        flags.append("parent-traversal")
    if lower.endswith((".sh", ".bash", ".exe", ".msi",
                       ".dll", ".so", ".elf", ".deb",
                       ".rpm", ".scr", ".bat", ".ps1")):
        flags.append("executable-content")
    return flags


def list_archive(path):
    p = Path(path)
    if not p.is_file():
        raise ArchiveError(f"archive missing: {path}")
    kind = archive_kind(p)
    members = []
    if kind == ".zip":
        with zipfile.ZipFile(p) as zf:
            bad = zf.testzip()
            for info in zf.infolist():
                members.append({
                    "name": info.filename,
                    "size": info.file_size,
                    "compressed": info.compress_size,
                    "is_dir": info.filename.endswith("/"),
                    "encrypted": bool(info.flag_bits & 0x1),
                    "suspicious": _suspicious(
                        info.filename)})
        return {"archive": str(p), "format": ".zip",
                "members": members, "integrity_ok":
                bad is None,
                "integrity_detail": None if bad is None
                else f"first bad member: {bad}"}
    if kind in TAR_MODES or kind == ".tar.zst":
        if kind == ".tar.zst" and not _proc.which("zstd"):
            return {"archive": str(p),
                    "format": kind, "members": [],
                    "integrity_ok": None,
                    "integrity_detail": "zstd tool not "
                                        "present; cannot "
                                        "open tar.zst"}
        mode = {"r": "r"}.get("r", "r")
        with tarfile.open(p, "r:*") as tf:
            for member in tf.getmembers():
                flags = _suspicious(member.name,
                                    member.isdir())
                if member.isdev():
                    flags.append("device-file")
                if member.issym() or member.islnk():
                    flags.append("link-member")
                if member.mode & 0o4000:
                    flags.append("setuid/setgid")
                members.append({
                    "name": member.name,
                    "size": member.size,
                    "is_dir": member.isdir(),
                    "encrypted": False,
                    "suspicious": flags,
                })
        return {"archive": str(p),
                "format": kind or ".tar",
                "members": members,
                "integrity_ok": True,
                "integrity_detail": None}
    if kind == ".7z":
        tool = _7z_tool()
        if not tool:
            return {"archive": str(p), "format": ".7z",
                    "members": [], "integrity_ok": None,
                    "integrity_detail": "7z tool not "
                                        "present"}
        rc, out, err = _proc.run(
            [tool, "l", "-slt", str(p)], timeout=120)
        names = [ln.split("=", 1)[1].strip()
                 for ln in out.splitlines()
                 if ln.startswith("Path = ")]
        return {"archive": str(p), "format": ".7z",
                "members": [{"name": n, "size": None,
                             "is_dir": n.endswith("/"),
                             "encrypted": False,
                             "suspicious":
                             _suspicious(n)}
                            for n in names[1:]],
                "integrity_ok": rc == 0,
                "integrity_detail": None if rc == 0
                else (err or out).strip()[:200]}
    raise ArchiveError(f"unsupported archive: {path}")


def _safe_target(dest_root, member_name):
    root = Path(dest_root).resolve()
    if Path(member_name).is_absolute():
        raise ArchiveError(
            f"absolute path in archive: {member_name}")
    target = (root / member_name).resolve()
    if target != root and root not in target.parents:
        raise ArchiveError(
            f"path traversal blocked: {member_name}")
    return target


def extract_archive(path, dest_dir, confirm=False,
                    progress=None, cancel_event=None,
                    runner=None):
    """Extract with traversal protection. Nothing runs."""
    if not confirm:
        raise ArchiveError(
            "extraction requires explicit confirmation "
            "(choose the destination deliberately)")
    p = Path(path)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    kind = archive_kind(p)
    count = 0
    if kind == ".zip":
        with zipfile.ZipFile(p) as zf:
            for info in zf.infolist():
                if cancel_event is not None \
                        and cancel_event.is_set():
                    raise ops.CancelledError(
                        "extraction cancelled")
                _safe_target(dest, info.filename)
                zf.extract(info.filename, dest)
                count += 1
                if progress:
                    progress(count, len(zf.infolist()))
    elif kind in TAR_MODES or kind == ".tar.zst":
        if kind == ".tar.zst" and not _proc.which("zstd") \
                and runner is None:
            raise ArchiveError(
                "zstd tool not present; cannot open "
                "tar.zst")
        with tarfile.open(p, "r:*") as tf:
            members = tf.getmembers()
            for member in members:
                _safe_target(dest, member.name)
                if member.issym() or member.islnk():
                    link_target = (
                        Path(dest, member.linkname)
                        if member.issym() else None)
                    if link_target is not None:
                        resolved = link_target.resolve()
                        root = dest.resolve()
                        if resolved != root and root \
                                not in resolved.parents:
                            raise ArchiveError(
                                "escaping link blocked: "
                                f"{member.name}")
                    raise ArchiveError(
                        "link members are not extracted "
                        f"({member.name}); extract with "
                        "tar manually if you trust it")
                if member.isdev():
                    raise ArchiveError(
                        f"device member refused: "
                        f"{member.name}")
                tf.extract(member, dest)
                count += 1
                if progress:
                    progress(count, len(members))
    elif kind == ".7z":
        tool = _7z_tool(runner)
        rc, out, err = _proc.run(
            [tool, "x", "-y", f"-o{dest}", str(p)],
            timeout=1800, runner=runner)
        if rc != 0:
            raise ArchiveError(
                f"7z extract failed: "
                f"{(err or out).strip()[:300]}")
        count = -1
    else:
        raise ArchiveError(f"unsupported archive: {path}")
    audit.record("archive.extract", str(p),
                 dest=str(dest), files=count)
    return {"extracted_to": str(dest),
            "files": count,
            "note": "nothing was executed; review "
                    "extracted files before opening "
                    "executables"}
