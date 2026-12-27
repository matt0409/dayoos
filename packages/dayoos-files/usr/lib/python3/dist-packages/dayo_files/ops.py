"""Real file operations (§2): browse/copy/move/rename/
trash/restore, with progress + cancellation plumbing.

Safety rules enforced here:
- copy/move never overwrite silently: existing targets
  raise ConflictError unless caller picks explicit
  auto-rename (Dayo-style "name (1).ext") — GUI asks.
- delete = move to freedesktop Trash (spec-compliant
  ~/.local/share/Trash info+files) unless the user
  explicitly requests permanent deletion (confirm gate
  in callers; empty_trash/perm_delete need confirm=True).
- moving a tree into itself is refused.
- symlinks are copied/moved as symlinks, never followed
  into targets outside the operation.
"""

import os
import shutil
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from . import audit

CHUNK = 1024 * 1024


class OpsError(Exception):
    pass


class ConflictError(OpsError):
    pass


class CancelledError(OpsError):
    pass


def _check_cancel(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise CancelledError("operation cancelled")


def file_info(path):
    p = Path(path)
    try:
        st = p.lstat()
    except OSError as exc:
        raise OpsError(f"cannot stat {path}: {exc}") \
            from exc
    mode = st.st_mode
    return {
        "name": p.name or str(p),
        "path": str(p),
        "is_dir": p.is_dir() and not p.is_symlink(),
        "is_symlink": p.is_symlink(),
        "is_file": p.is_file(),
        "size": st.st_size if p.is_file() else None,
        "mtime": st.st_mtime,
        "mtime_iso": datetime.fromtimestamp(
            st.st_mtime).isoformat(timespec="seconds"),
        "mode": oct(mode & 0o7777),
        "uid": st.st_uid, "gid": st.st_gid,
        "hidden": p.name.startswith("."),
        "extension": p.suffix.lower().lstrip(".") or None,
    }


def list_dir(path, include_hidden=False):
    """Lazy single-level listing (no recursion)."""
    root = Path(path)
    if not root.is_dir():
        raise OpsError(f"not a directory: {path}")
    entries = []
    skipped = 0
    try:
        children = list(root.iterdir())
    except OSError as exc:
        raise OpsError(f"cannot list {path}: {exc}") from exc
    for child in children:
        if not include_hidden and child.name.startswith("."):
            continue
        try:
            entries.append(file_info(child))
        except OpsError:
            skipped += 1
    entries.sort(key=lambda e: (not e["is_dir"],
                                e["name"].lower()))
    return {"path": str(root), "entries": entries,
            "skipped_unreadable": skipped}


def _free_name(target):
    p = Path(target)
    if not p.exists() and not p.is_symlink():
        return p
    stem, suffix = p.stem, p.suffix
    parent = p.parent
    index = 1
    while True:
        candidate = parent / f"{stem} ({index}){suffix}"
        if not candidate.exists() \
                and not candidate.is_symlink():
            return candidate
        index += 1


def resolve_target(target, on_conflict="error"):
    """on_conflict: error | rename (auto free name)."""
    target = Path(target)
    if target.exists() or target.is_symlink():
        if on_conflict == "rename":
            return _free_name(target)
        raise ConflictError(
            f"target already exists: {target} "
            f"(choose rename/overwrite explicitly)")
    return target


def _copy_file(src, dst, progress=None, cancel_event=None,
               total_hint=0):
    done = 0
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while True:
            _check_cancel(cancel_event)
            block = fin.read(CHUNK)
            if not block:
                break
            fout.write(block)
            done += len(block)
            if progress:
                progress(done, total_hint)
    shutil.copystat(src, dst)


def copy_path(src, dst, on_conflict="error",
              progress=None, cancel_event=None):
    src, dst = Path(src), Path(dst)
    if not src.exists() and not src.is_symlink():
        raise OpsError(f"source missing: {src}")
    if src.is_symlink():
        target = resolve_target(dst, on_conflict)
        os.symlink(os.readlink(src), target)
        return {"copied": str(target), "kind": "symlink"}
    if src.is_dir():
        if dst.exists() or dst.is_symlink():
            dst = resolve_target(dst, on_conflict)
        total = tree_size(src)
        copied = [0]

        def _progress(done, _hint):
            copied[0] = done
            if progress:
                progress(done, total)
        shutil.copytree(
            src, dst,
            symlinks=True,
            copy_function=lambda s, d: _copy_file(
                s, d, progress=_progress,
                cancel_event=cancel_event,
                total_hint=total))
        audit.record("file.copy", f"{src} -> {dst}",
                     bytes=total)
        return {"copied": str(dst), "kind": "directory",
                "bytes": total}
    target = resolve_target(dst, on_conflict)
    total = src.stat().st_size
    _copy_file(src, target, progress=progress,
               cancel_event=cancel_event, total_hint=total)
    audit.record("file.copy", f"{src} -> {target}",
                 bytes=total)
    return {"copied": str(target), "kind": "file",
            "bytes": total}


def tree_size(root):
    """Apparent size of a tree (files only, no follow)."""
    root = Path(root)
    if root.is_file() and not root.is_symlink():
        return root.stat().st_size
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not Path(dirpath, d).is_symlink()]
        for name in filenames:
            p = Path(dirpath, name)
            try:
                if not p.is_symlink():
                    total += p.stat().st_size
            except OSError:
                continue
    return total


def _is_within(child, parent):
    try:
        Path(child).resolve().relative_to(
            Path(parent).resolve())
        return True
    except (ValueError, OSError):
        return False


def move_path(src, dst, on_conflict="error",
              progress=None, cancel_event=None):
    src, dst = Path(src), Path(dst)
    if not src.exists() and not src.is_symlink():
        raise OpsError(f"source missing: {src}")
    if src.is_dir() and not src.is_symlink() \
            and _is_within(dst, src):
        raise OpsError(
            "cannot move a folder into itself")
    if dst.exists() or dst.is_symlink():
        dst = resolve_target(dst, on_conflict)
    try:
        os.rename(src, dst)
        method = "rename"
    except OSError:
        # cross-device: copy then remove (cancellable copy)
        result = copy_path(src, dst, on_conflict="error",
                           progress=progress,
                           cancel_event=cancel_event)
        dst = Path(result["copied"])
        if src.is_dir() and not src.is_symlink():
            shutil.rmtree(src)
        else:
            src.unlink()
        method = "copy+delete"
    audit.record("file.move", f"{src} -> {dst}",
                 method=method)
    return {"moved": str(dst), "from": str(src),
            "method": method}


def rename_path(path, new_name):
    p = Path(path)
    name = str(new_name or "").strip()
    if not name or "/" in name or name in (".", ".."):
        raise OpsError(f"invalid new name {new_name!r}")
    target = p.parent / name
    if target.exists() or target.is_symlink():
        raise ConflictError(
            f"target already exists: {target}")
    os.rename(p, target)
    audit.record("file.rename", f"{p} -> {target}")
    return {"renamed": str(target), "from": str(p)}


def duplicate_path(path, on_conflict="rename",
                   progress=None, cancel_event=None):
    p = Path(path)
    if p.is_dir() and not p.is_symlink():
        candidate = p.parent / f"{p.name} copy"
    elif "." in p.name:
        stem, suffix = p.stem, p.suffix
        candidate = p.parent / f"{stem} copy{suffix}"
    else:
        candidate = p.parent / f"{p.name} copy"
    return copy_path(p, candidate,
                     on_conflict=on_conflict,
                     progress=progress,
                     cancel_event=cancel_event)


def make_dir(parent, name):
    parent = Path(parent)
    name = str(name or "").strip()
    if not name or "/" in name:
        raise OpsError(f"invalid folder name {name!r}")
    target = parent / name
    if target.exists():
        raise ConflictError(f"already exists: {target}")
    target.mkdir(parents=False)
    audit.record("dir.create", str(target))
    return {"created": str(target)}


def make_file(parent, name, content=""):
    parent = Path(parent)
    name = str(name or "").strip()
    if not name or "/" in name:
        raise OpsError(f"invalid file name {name!r}")
    target = parent / name
    if target.exists():
        raise ConflictError(f"already exists: {target}")
    target.write_text(content, encoding="utf-8")
    audit.record("file.create", str(target))
    return {"created": str(target)}


# ------------------------------------------------------------------ #
# Freedesktop Trash (~/.local/share/Trash/{info,files})

def trash_root(home=None):
    base = Path(home) if home else Path.home()
    return base / ".local" / "share" / "Trash"


def _trash_info_escape(path):
    return urllib.parse.quote(str(path), safe="/")


def move_to_trash(path, home=None):
    src = Path(path)
    if not src.exists() and not src.is_symlink():
        raise OpsError(f"source missing: {src}")
    root = trash_root(home)
    files_dir = root / "files"
    info_dir = root / "info"
    files_dir.mkdir(parents=True, exist_ok=True)
    info_dir.mkdir(parents=True, exist_ok=True)
    dest = _free_name(files_dir / src.name)
    info_path = info_dir / (dest.name + ".trashinfo")
    deletion = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    info_path.write_text(
        "[Trash Info]\n"
        f"Path={_trash_info_escape(src.resolve())}\n"
        f"DeletionDate={deletion}\n", encoding="utf-8")
    try:
        os.rename(src, dest)
    except OSError:
        copy_path(src, dest, on_conflict="error")
        if src.is_dir() and not src.is_symlink():
            shutil.rmtree(src)
        else:
            src.unlink()
    audit.record("file.trash", str(src),
                 trashed_as=dest.name)
    return {"trashed": dest.name, "from": str(src),
            "info": str(info_path)}


def list_trash(home=None):
    root = trash_root(home)
    info_dir = root / "info"
    files_dir = root / "files"
    items = []
    if info_dir.is_dir():
        for info in sorted(info_dir.glob("*.trashinfo")):
            name = info.name[: -len(".trashinfo")]
            original, deleted = None, None
            try:
                for line in info.read_text(
                        errors="ignore").splitlines():
                    if line.startswith("Path="):
                        original = urllib.parse.unquote(
                            line[5:].strip())
                    elif line.startswith("DeletionDate="):
                        deleted = line.split("=", 1)[1] \
                            .strip()
            except OSError:
                continue
            trashed = files_dir / name
            size = None
            try:
                size = tree_size(trashed) \
                    if trashed.exists() else None
            except OSError:
                size = None
            items.append({
                "name": name, "original_path": original,
                "deleted_at": deleted,
                "size": size,
                "exists": trashed.exists()
                or trashed.is_symlink(),
                "info": str(info),
            })
    return {"trash_root": str(root), "items": items,
            "count": len(items),
            "total_bytes": sum(i["size"] or 0
                               for i in items)}


def restore_from_trash(name, home=None,
                       on_conflict="error"):
    root = trash_root(home)
    trashed = root / "files" / name
    info = root / "info" / (name + ".trashinfo")
    if not trashed.exists() and not trashed.is_symlink():
        raise OpsError(f"trashed item missing: {name}")
    original = None
    if info.is_file():
        for line in info.read_text(
                errors="ignore").splitlines():
            if line.startswith("Path="):
                original = urllib.parse.unquote(
                    line[5:].strip())
    if not original:
        raise OpsError(
            f"cannot read original path for {name}")
    dest = resolve_target(Path(original), on_conflict)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(trashed, dest)
    except OSError:
        copy_path(trashed, dest, on_conflict="error")
        if trashed.is_dir() and not trashed.is_symlink():
            shutil.rmtree(trashed)
        else:
            trashed.unlink()
    if info.is_file():
        info.unlink()
    audit.record("file.restore", f"{name} -> {dest}")
    return {"restored": str(dest), "name": name}


_PROTECTED_DELETE = frozenset(
    Path(x) for x in ("/", "/etc", "/boot", "/usr", "/bin",
                      "/sbin", "/lib", "/lib64", "/sys",
                      "/proc", "/dev", "/run", "/var",
                      "/opt", "/srv", "/home"))


def delete_permanent(path, confirm=False):
    """Irreversible. Callers gate with explicit confirm.

    Safety rails: refuses "/", your home directory itself,
    system directories, and any ancestor of your home —
    permanent deletion is for files inside your own work
    areas, never for the filesystem structure itself."""
    if not confirm:
        raise OpsError(
            "permanent deletion requires explicit "
            "confirmation (trash restore is safer)")
    p = Path(path)
    try:
        resolved = p.resolve()
    except OSError:
        resolved = p
    home = Path.home()
    if resolved in _PROTECTED_DELETE or resolved == home:
        raise OpsError(
            f"refusing permanent deletion of protected "
            f"path: {resolved}")
    try:
        home.relative_to(resolved)
    except ValueError:
        pass
    else:
        raise OpsError(
            f"refusing permanent deletion of {resolved}: "
            f"it contains your home directory")
    if not p.exists() and not p.is_symlink():
        raise OpsError(f"missing: {path}")
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    else:
        p.unlink()
    audit.record("file.delete_permanent", str(p))
    return {"deleted": str(p)}


def empty_trash(confirm=False, home=None):
    if not confirm:
        raise OpsError(
            "emptying trash requires explicit confirmation")
    listing = list_trash(home)
    removed = []
    for item in listing["items"]:
        root = trash_root(home)
        trashed = root / "files" / item["name"]
        try:
            if trashed.is_dir() and not trashed.is_symlink():
                shutil.rmtree(trashed)
            elif trashed.exists() or trashed.is_symlink():
                trashed.unlink()
            Path(item["info"]).unlink(missing_ok=True)
            removed.append(item["name"])
        except OSError:
            continue
    audit.record("trash.empty", f"{len(removed)} items")
    return {"emptied": removed,
            "freed_bytes_hint": listing["total_bytes"],
            "warning": "trash contents are gone; "
                       "this cannot be undone"}
