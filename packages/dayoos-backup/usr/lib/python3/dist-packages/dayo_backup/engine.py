"""Core Dayo Backup engine: rsync/copy backups, manifests, integrity
verification, selective restore with conflict handling, retention pruning,
storage inspection, scheduling calculations and Btrfs snapshot detection.

Design rules enforced here:
  * Nothing is overwritten on restore without an explicit decision, and
    overwritten files are first copied to a safety directory.
  * A backup becomes visible only when complete.  Work happens in a
    ``.incomplete-<id>`` directory and is renamed atomically on success, so an
    interrupted run can never masquerade as a valid backup.
  * Every completed backup carries a MANIFEST.json with the SHA-256 of each
    file, so later corruption is detectable (``verify_backup``).
  * Retention never deletes the only remaining valid backup.
  * Capabilities are detected (rsync/borg/btrfs binaries, actual filesystem
    type) and reported honestly -- never assumed.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_VERSION = 1
MANIFEST_NAME = "MANIFEST.json"
STATE_NAME = "state.json"
LOCK_NAME = ".dayo-backup.lock"
SPACE_MARGIN = 1.02


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class BackupError(Exception):
    """Base class for backup/restore failures."""


class CancelledError(BackupError):
    """The operation was cancelled by the user."""


class InsufficientSpaceError(BackupError):
    def __init__(self, needed, available, where):
        super().__init__(
            f"Not enough free space at {where}: need ~{needed} bytes, "
            f"only {available} bytes available."
        )
        self.needed = needed
        self.available = available
        self.where = where


class IntegrityError(BackupError):
    """A backup failed integrity verification."""

    def __init__(self, message, failures=None):
        super().__init__(message)
        self.failures = failures or []


class ConflictError(BackupError):
    """Restore would overwrite existing files."""

    def __init__(self, conflicts):
        super().__init__(
            "Restore would overwrite %d existing file(s). Re-run with an "
            "explicit overwrite decision." % len(conflicts)
        )
        self.conflicts = conflicts


class UnsupportedError(BackupError):
    """The requested capability is not supported by this system."""


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def now_iso(dt=None):
    dt = dt or datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _parse_iso(text):
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sanitize_label(label):
    label = re.sub(r"[^A-Za-z0-9._-]+", "-", (label or "").strip()).strip("-.")
    return label[:40]


def new_backup_id(label=""):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = _sanitize_label(label)
    uniq = uuid.uuid4().hex[:6]
    base = f"{stamp}-{uniq}"
    return f"{base}-{suffix}" if suffix else base


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def _fsync_dir(path):
    try:
        fd = os.open(str(path), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _atomic_write_json(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False, sort_keys=False)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    _fsync_dir(path.parent)


def available_bytes(path):
    st = os.statvfs(str(path))
    return st.f_bavail * st.f_frsize


def _is_within(child, parent):
    child, parent = os.path.abspath(child), os.path.abspath(parent)
    return child == parent or child.startswith(parent + os.sep)


def tree_size(paths):
    """Total bytes/count of regular files under *paths* (no symlink follow)."""
    total, count = 0, 0
    for raw in paths:
        p = Path(raw)
        if p.is_symlink() or p.is_file():
            total += p.lstat().st_size
            count += 1
        elif p.is_dir():
            for root, dirs, files in os.walk(p):
                for name in list(dirs):
                    full = Path(root) / name
                    if full.is_symlink():
                        total += full.lstat().st_size
                        count += 1
                        dirs.remove(name)
                for name in files:
                    full = Path(root) / name
                    try:
                        total += full.lstat().st_size
                        count += 1
                    except OSError:
                        pass
    return total, count


def _check_space(dest_dir, needed, what="backup"):
    free = available_bytes(dest_dir)
    if needed > 0 and free < needed * SPACE_MARGIN:
        raise InsufficientSpaceError(int(needed * SPACE_MARGIN), free, str(dest_dir))


class _FileLock:
    """Exclusive advisory lock so two backups never write one destination."""

    def __init__(self, dest_dir):
        self.path = Path(dest_dir) / LOCK_NAME
        self.fd = None

    def __enter__(self):
        import fcntl

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self.fd)
            self.fd = None
            raise BackupError(
                f"Destination {self.path.parent} is busy: another backup "
                "operation is running (lock file present)."
            )
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        return False


def _emit(progress, event):
    if progress is None:
        return
    try:
        progress(event)
    except Exception:
        pass


def _check_cancel(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise CancelledError("Operation cancelled by user.")


# --------------------------------------------------------------------------- #
# Copy backends
# --------------------------------------------------------------------------- #
def rsync_command(sources, data_root):
    """Build the rsync argv (kept pure so it can be unit-tested)."""
    return [
        "rsync", "-aH", "--relative", "--protect-args",
        "--info=progress2", "--no-inc-update",
        *[str(s) for s in sources], str(data_root) + "/",
    ]


def parse_rsync_progress(line):
    """Parse an rsync ``--info=progress2`` line -> (bytes_done, percent)|None."""
    m = re.search(r"^\s*([\d,]+)\s+(\d{1,3})%\s", line)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", "")), int(m.group(2))
    except ValueError:
        return None


def _copy_rsync(sources, data_root, progress, cancel_event):
    cmd = rsync_command(sources, data_root)
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        bufsize=1,
    )
    tail = []
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            _check_cancel(cancel_event)
            parsed = parse_rsync_progress(line)
            if parsed:
                done, pct = parsed
                _emit(progress, {"type": "progress", "bytes_done": done,
                                 "percent": pct, "current": line.strip()})
            tail.append(line.rstrip())
            if len(tail) > 30:
                tail.pop(0)
        rc = proc.wait()
        proc.stdout.close()
    except (CancelledError, KeyboardInterrupt):
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise CancelledError("Backup cancelled; partial data kept in the "
                             "incomplete directory for inspection.")
    if rc != 0:
        raise BackupError(
            "rsync failed with exit code %d:\n%s" % (rc, "\n".join(tail[-10:]))
        )


def _copy_symlink(src, dst):
    target = os.readlink(src)
    if os.path.lexists(dst):
        if dst.is_dir() and not dst.is_symlink():
            shutil.rmtree(dst)
        else:
            dst.unlink()
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, dst)
    try:
        st = src.lstat()
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns), follow_symlinks=False)
    except OSError:
        pass


def _copy_internal(sources, data_root, total, progress, cancel_event, errors):
    data_root = Path(data_root)
    copied = 0

    def note_done(path, size):
        nonlocal copied
        copied += size
        pct = int(copied * 100 / total) if total > 0 else 100
        _emit(progress, {"type": "progress", "bytes_done": copied,
                         "percent": min(pct, 100), "current": str(path)})

    def copy_one(src, dst):
        _check_cancel(cancel_event)
        try:
            if src.is_symlink():
                _copy_symlink(src, dst)
                note_done(src, src.lstat().st_size)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst, follow_symlinks=False)
                note_done(src, src.stat().st_size)
            elif src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
                for entry in sorted(src.iterdir(), key=lambda p: p.name):
                    if entry.is_symlink() or entry.is_file():
                        copy_one(entry, dst / entry.name)
                    elif entry.is_dir():
                        copy_one(entry, dst / entry.name)
        except CancelledError:
            raise
        except OSError as exc:
            errors.append({"path": str(src), "error": str(exc)})

    for raw in sources:
        src = Path(raw)
        # Mirror the absolute path: /home/u/Documents -> data/home/u/Documents
        rel = str(src).lstrip("/")
        copy_one(src, data_root / rel)
    _emit(progress, {"type": "progress", "bytes_done": copied,
                     "percent": 100, "current": ""})
    return copied


# --------------------------------------------------------------------------- #
# Manifest handling
# --------------------------------------------------------------------------- #
def _scan_data_files(tmp_dir, include_hashes=True):
    """Files/symlinks under <tmp>/data, relative to the backup root."""
    entries = []
    data = Path(tmp_dir) / "data"
    if not data.exists():
        return entries
    for root, dirs, files in os.walk(data):
        for name in list(dirs):
            full = Path(root) / name
            if full.is_symlink():
                dirs.remove(name)
                entries.append(full)
        for name in files:
            entries.append(Path(root) / name)
    out = []
    for full in sorted(entries, key=lambda p: str(p)):
        rel = "data/" + full.relative_to(data).as_posix()
        st = full.lstat()
        if full.is_symlink():
            digest = hashlib.sha256(os.readlink(full).encode()).hexdigest()
            kind = "symlink"
        elif include_hashes:
            digest = sha256_file(full)
            kind = "file"
        else:
            digest = None
            kind = "file"
        out.append({
            "path": rel,
            "type": kind,
            "size": st.st_size,
            "sha256": digest,
            "mtime": datetime.fromtimestamp(
                st.st_mtime, tz=timezone.utc).isoformat(timespec="seconds"),
            "mode": oct(st.st_mode & 0o7777),
        })
    return out


def load_manifest(backup_dir):
    path = Path(backup_dir) / MANIFEST_NAME
    if not path.is_file():
        raise BackupError(f"No {MANIFEST_NAME} in {backup_dir} (not a Dayo backup?).")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def list_backups(dest, include_incomplete=False):
    """Complete backups in *dest* (newest first), as manifest dicts enriched
    with ``backup_dir``.  Incomplete/failed dirs are included only on request.
    """
    dest = Path(dest)
    results = []
    if not dest.is_dir():
        return results
    for entry in sorted(dest.iterdir(), key=lambda p: p.name, reverse=True):
        if not entry.is_dir():
            continue
        is_partial = entry.name.startswith(".incomplete-") or \
            entry.name.startswith(".failed-")
        if is_partial and not include_incomplete:
            continue
        manifest_path = entry / MANIFEST_NAME
        if not manifest_path.is_file():
            continue
        try:
            data = load_manifest(entry)
        except (BackupError, ValueError, OSError):
            continue
        data = dict(data)
        data["backup_dir"] = str(entry)
        data["partial"] = bool(is_partial or data.get("status") != "complete")
        results.append(data)
    results.sort(key=lambda d: d.get("created_at", ""), reverse=True)
    return results


def _dest_state_path(dest):
    return Path(dest) / STATE_NAME


def record_success(dest, manifest):
    """Note the newest completed backup in the destination state file."""
    path = _dest_state_path(dest)
    state = {}
    if path.is_file():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            state = {}
    state.update({
        "schema": SCHEMA_VERSION,
        "last_backup_at": manifest.get("created_at"),
        "last_backup_id": manifest.get("backup_id"),
        "last_type": manifest.get("type"),
        "last_engine": manifest.get("engine"),
        "total_backups": len(list_backups(dest)),
    })
    try:
        _atomic_write_json(path, state)
    except OSError:
        pass


# --------------------------------------------------------------------------- #
# Create backup
# --------------------------------------------------------------------------- #
def create_backup(sources, dest, backup_type="personal", engine="auto",
                  label="", progress=None, cancel_event=None,
                  include_hashes=True, scope=None, check_space=True):
    """Create a backup of *sources* into *dest* and return its manifest.

    *backup_type*: ``personal`` (files under a home/data area) or ``config``
    (application/system configuration; ``scope`` = ``user`` | ``system``).
    System-scope config requires root and refuses to run unprivileged rather
    than silently capturing a partial copy.
    """
    if backup_type not in ("personal", "config"):
        raise BackupError(f"Unknown backup type: {backup_type!r}")
    sources = [str(s) for s in sources]
    if not sources:
        raise BackupError("No sources selected for backup.")
    for s in sources:
        if not os.path.lexists(s):
            raise BackupError(f"Source does not exist: {s}")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for s in sources:
        if _is_within(dest, s) and os.path.abspath(dest) != os.path.abspath(s):
            raise BackupError(
                f"Destination {dest} is inside source {s}; backing up would "
                "recurse into itself. Choose a different destination.")
    if backup_type == "config" and scope == "system" and hasattr(os, "geteuid") \
            and os.geteuid() != 0:
        raise BackupError(
            "System configuration backup requires administrator privileges. "
            "Re-run with pkexec/sudo: sudo dayo-backup create --type config "
            "--scope system ...")
    if backup_type == "config" and scope is None:
        scope = "user"

    backend = engine
    if backend == "auto":
        backend = "rsync" if shutil.which("rsync") else "copy"
    if backend == "rsync" and not shutil.which("rsync"):
        raise UnsupportedError(
            "rsync was requested but is not installed on this system.")
    if backend not in ("rsync", "copy"):
        raise BackupError(f"Unknown copy engine: {engine!r}")

    total_bytes, _count = tree_size(sources)
    if check_space:
        _check_space(dest, total_bytes)

    backup_id = new_backup_id(label)
    tmp_dir = dest / f".incomplete-{backup_id}"
    data_root = tmp_dir / "data"
    data_root.mkdir(parents=True, exist_ok=False)
    manifest = {
        "schema": SCHEMA_VERSION,
        "backup_id": backup_id,
        "type": backup_type,
        "scope": scope,
        "engine": backend,
        "created_at": now_iso(),
        "hostname": os.uname().nodename if hasattr(os, "uname") else "unknown",
        "sources": sources,
        "status": "incomplete",
        "encrypted": False,
        "total_bytes": total_bytes,
        "files": [],
        "errors": [],
    }
    errors = []
    try:
        with _FileLock(dest):
            if backend == "rsync":
                _copy_rsync(sources, data_root, progress, cancel_event)
            else:
                _copy_internal(sources, data_root, total_bytes, progress,
                               cancel_event, errors)
            manifest["errors"] = errors
            if include_hashes:
                _emit(progress, {"type": "phase", "phase": "hashing",
                                 "current": "Computing checksums…"})
            manifest["files"] = _scan_data_files(tmp_dir, include_hashes)
            manifest["file_count"] = len(manifest["files"])
            manifest["stored_bytes"] = sum(f["size"] for f in manifest["files"])
            if errors:
                raise BackupError(
                    "%d item(s) could not be copied (see manifest errors); "
                    "the copy was NOT marked complete. First error: %s"
                    % (len(errors), errors[0]["error"]))
            manifest["status"] = "complete"
            manifest["completed_at"] = now_iso()
            _atomic_write_json(tmp_dir / MANIFEST_NAME, manifest)
            final_dir = dest / backup_id
            os.rename(tmp_dir, final_dir)
            _fsync_dir(dest)
    except BaseException:
        # Preserve whatever was copied for inspection/resume decisions, with a
        # manifest that plainly says the backup did NOT complete.
        if tmp_dir.is_dir():
            manifest["status"] = "incomplete"
            manifest["errors"] = errors
            try:
                _atomic_write_json(tmp_dir / MANIFEST_NAME, manifest)
            except OSError:
                pass
            failed = dest / f".failed-{backup_id}"
            try:
                if not failed.exists():
                    os.rename(tmp_dir, failed)
            except OSError:
                pass
        raise
    if backup_type == "config":
        try:
            os.chmod(final_dir, 0o700)
        except OSError:
            pass
    record_success(dest, manifest)
    manifest["backup_dir"] = str(final_dir)
    return manifest


# --------------------------------------------------------------------------- #
# Verify
# --------------------------------------------------------------------------- #
def verify_backup(backup_dir, progress=None):
    """Recompute every manifest SHA-256. Returns a report dict; raises
    IntegrityError only via the report (callers decide), never fabricates."""
    backup_dir = Path(backup_dir)
    manifest = load_manifest(backup_dir)
    failures = []
    checked = 0
    for entry in manifest.get("files", []):
        checked += 1
        full = backup_dir / entry["path"]
        _emit(progress, {"type": "verify", "current": entry["path"],
                         "checked": checked})
        if not os.path.lexists(full):
            failures.append({"path": entry["path"], "reason": "missing"})
            continue
        if entry.get("sha256") is None:
            failures.append({"path": entry["path"], "reason": "no hash recorded"})
            continue
        if full.is_symlink():
            actual = hashlib.sha256(os.readlink(full).encode()).hexdigest()
        elif full.is_file():
            if full.stat().st_size != entry.get("size"):
                failures.append({"path": entry["path"], "reason": "size changed"})
                continue
            actual = sha256_file(full)
        else:
            failures.append({"path": entry["path"], "reason": "type changed"})
            continue
        if actual != entry["sha256"]:
            failures.append({"path": entry["path"], "reason": "checksum mismatch",
                             "expected": entry["sha256"], "actual": actual})
    return {
        "backup_id": manifest.get("backup_id"),
        "backup_dir": str(backup_dir),
        "checked": checked,
        "failures": failures,
        "ok": not failures,
        "verified_at": now_iso(),
    }


# --------------------------------------------------------------------------- #
# Restore
# --------------------------------------------------------------------------- #
def _normalize_selection(selection, manifest_files):
    """Map user selections (absolute source paths, stored paths, or directory
    prefixes) to manifest file paths. Rejects traversal outside the backup."""
    selected = set()
    known = {f["path"] for f in manifest_files}
    for sel in selection or []:
        sel = str(sel)
        if ".." in Path(sel).parts:
            raise BackupError(f"Refusing path outside the backup: {sel!r}")
        candidates = []
        if sel in known:
            candidates.append(sel)
        abs_rel = sel.lstrip("/")
        stored = "data/" + abs_rel
        if stored in known:
            candidates.append(stored)
        # Directory selection: everything under the prefix.
        for prefix in (sel.rstrip("/"), stored.rstrip("/")):
            for path in known:
                if path == prefix or path.startswith(prefix + "/"):
                    candidates.append(path)
        if not candidates:
            raise BackupError(f"Selection not found in backup: {sel!r}")
        selected.update(candidates)
    if not selected:
        return sorted(known)
    return sorted(selected)


def dest_rel(rel, strip_prefix=""):
    """Target-relative path for a staging-relative path."""
    if strip_prefix and rel.startswith(strip_prefix):
        return rel[len(strip_prefix):]
    return rel


def apply_restore(staging_root, target_root, rel_paths, overwrite=False,
                  skip_conflicts=False, make_safety=True, progress=None,
                  cancel_event=None, strip_prefix=""):
    """Copy *rel_paths* (relative to *staging_root*) into *target_root*.

    ``strip_prefix`` removes a leading stored-layout prefix (e.g. ``data/``)
    from destination paths, so restoring stored ``data/home/u/file`` into
    target ``/`` yields ``/home/u/file``, not ``/data/home/u/file``.

    Conflicts are resolved by the caller's explicit flags.  When overwriting,
    each replaced file is first copied into
    ``<target>/.dayo-safety-<timestamp>/`` so a restore can be undone by hand.
    Returned path lists use *destination-relative* paths.
    """
    staging_root, target_root = Path(staging_root), Path(target_root)
    target_root.mkdir(parents=True, exist_ok=True)
    _check_space(target_root, sum(
        (staging_root / r).lstat().st_size for r in rel_paths
        if os.path.lexists(staging_root / r)))

    pairs = [(r, dest_rel(r, strip_prefix)) for r in rel_paths]
    conflicts = [d for _s, d in pairs
                 if os.path.lexists(target_root / d)]
    if conflicts and not overwrite and not skip_conflicts:
        raise ConflictError(conflicts)
    conflict_set = set(conflicts)
    to_restore = [(s, d) for s, d in pairs if d not in conflict_set] \
        if skip_conflicts else pairs

    safety_dir = None
    if conflicts and overwrite and make_safety:
        safety_dir = target_root / (".dayo-safety-" +
                                    datetime.now().strftime("%Y%m%d-%H%M%S"))
        safety_dir.mkdir(parents=True, exist_ok=False)
        restore_dests = {d for _s, d in to_restore}
        for drel in conflicts:
            if drel not in restore_dests:
                continue
            src_existing = target_root / drel
            keep = safety_dir / drel
            keep.parent.mkdir(parents=True, exist_ok=True)
            try:
                if src_existing.is_symlink():
                    _copy_symlink(src_existing, keep)
                elif src_existing.is_file():
                    shutil.copy2(src_existing, keep)
                # Directories conflicting with a file are left alone and the
                # per-file copy below will report the problem.
            except OSError:
                pass

    restored, skipped = [], []
    total = len(to_restore)
    for idx, (rel, drel) in enumerate(to_restore, 1):
        _check_cancel(cancel_event)
        src = staging_root / rel
        dst = target_root / drel
        if drel in conflict_set and not overwrite:
            skipped.append(drel)
            continue
        try:
            if src.is_symlink():
                _copy_symlink(src, dst)
            elif src.is_file():
                if dst.is_dir() and not dst.is_symlink():
                    raise BackupError(
                        f"Cannot restore file over directory: {dst}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                if os.path.lexists(dst):
                    dst.unlink()
                shutil.copy2(src, dst, follow_symlinks=False)
            else:
                continue
        except OSError as exc:
            raise BackupError(f"Restore failed for {drel}: {exc}") from exc
        restored.append(drel)
        _emit(progress, {"type": "restore", "current": drel,
                         "done": idx, "total": total,
                         "percent": int(idx * 100 / total) if total else 100})
    if skip_conflicts:
        skipped = conflicts
    return {"restored": restored, "skipped_conflicts": skipped,
            "conflicts": conflicts, "safety_dir": str(safety_dir) if safety_dir else None}

def restore_backup(backup_dir, target_root, selection=None, overwrite=False,
                   skip_conflicts=False, make_safety=True, verify_first=True,
                   progress=None, cancel_event=None):
    """Restore files from a completed rsync/copy backup.

    *selection*: absolute source paths, stored paths, or directory prefixes.
    Restores under *target_root* preserving the stored layout
    (``<target>/home/<user>/...``) unless the caller manages staging itself.
    """
    backup_dir = Path(backup_dir)
    manifest = load_manifest(backup_dir)
    if manifest.get("status") != "complete":
        raise IntegrityError(
            f"Backup {backup_dir} is not marked complete "
            f"(status={manifest.get('status')!r}); refusing to restore from it.")
    if verify_first:
        report = verify_backup(backup_dir, progress)
        if not report["ok"]:
            raise IntegrityError(
                "Backup integrity verification failed; restore aborted. "
                "Failures: " + "; ".join(
                    f"{f['path']} ({f['reason']})" for f in report["failures"][:5]),
                failures=report["failures"])
    rel_paths = _normalize_selection(selection, manifest.get("files", []))
    result = apply_restore(backup_dir, target_root, rel_paths,
                           overwrite=overwrite, skip_conflicts=skip_conflicts,
                           make_safety=make_safety, progress=progress,
                           cancel_event=cancel_event, strip_prefix="data/")
    result["backup_id"] = manifest.get("backup_id")
    result["files_selected"] = len(rel_paths)
    return result


def delete_backup(dest, backup_id, allow_last=False):
    """Delete one backup. Refuses to delete the only remaining valid backup
    unless *allow_last* is explicitly set."""
    if not backup_id or "/" in backup_id or ".." in backup_id:
        raise BackupError(f"Invalid backup id: {backup_id!r}")
    dest = Path(dest)
    target = dest / backup_id
    if not target.is_dir():
        raise BackupError(f"Backup not found: {backup_id}")
    valid = [b for b in list_backups(dest) if not b.get("partial")]
    if len(valid) <= 1 and valid and valid[0]["backup_id"] == backup_id \
            and not allow_last:
        raise BackupError(
            "Refusing to delete the only remaining valid backup "
            f"({backup_id}). Pass allow_last/--allow-delete-last to override.")
    shutil.rmtree(target)
    return {"deleted": backup_id}


# --------------------------------------------------------------------------- #
# Retention
# --------------------------------------------------------------------------- #
def retention_plan(dest, policy, now=None):
    """Compute keep/delete sets. Pure decision function (no deletion)."""
    policy = policy or {}
    keep_last = int(policy.get("keep_last", 3))
    keep_daily = int(policy.get("keep_daily", 7))
    keep_weekly = int(policy.get("keep_weekly", 4))
    keep_monthly = int(policy.get("keep_monthly", 6))
    max_bytes = policy.get("max_total_bytes")
    keep_minimum = int(policy.get("keep_minimum", 1))

    all_backups = list_backups(dest, include_incomplete=True)
    valid = [b for b in all_backups if not b.get("partial")]
    valid.sort(key=lambda b: b.get("created_at", ""), reverse=True)

    reasons = {}

    def keep(b, why):
        reasons.setdefault(b["backup_id"], []).append(why)

    for b in valid[:keep_last]:
        keep(b, "keep_last")
    seen_days, seen_weeks, seen_months = set(), set(), set()
    for b in valid:
        dt = _parse_iso(b.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc)
        day, week, month = dt.date(), dt.isocalendar()[:2], (dt.year, dt.month)
        if day not in seen_days and len(seen_days) < keep_daily:
            seen_days.add(day)
            keep(b, "daily")
        if week not in seen_weeks and len(seen_weeks) < keep_weekly:
            seen_weeks.add(week)
            keep(b, "weekly")
        if month not in seen_months and len(seen_months) < keep_monthly:
            seen_months.add(month)
            keep(b, "monthly")
    if valid and not reasons:
        keep(valid[0], "only-valid-backup")

    delete = []
    for b in valid:
        if b["backup_id"] not in reasons:
            delete.append({"backup_id": b["backup_id"],
                           "backup_dir": b["backup_dir"],
                           "bytes": b.get("stored_bytes", 0),
                           "reason": "outside retention policy"})
    # Incomplete/interrupted leftovers older than a day are cleanup candidates.
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=1)
    for b in all_backups:
        if not b.get("partial"):
            continue
        dt = _parse_iso(b.get("created_at"))
        if dt and dt < cutoff:
            delete.append({"backup_id": b["backup_id"],
                           "backup_dir": b["backup_dir"],
                           "bytes": b.get("stored_bytes", 0),
                           "reason": "interrupted/failed backup (>24h old)"})
    projected = sum(b.get("stored_bytes", 0) for b in valid
                    if b["backup_id"] in reasons)
    if max_bytes:
        # Oldest-first until under the cap, respecting keep_minimum and never
        # deleting the newest valid backup.
        deletable = sorted(
            (b for b in valid if b["backup_id"] in reasons
             and b["backup_id"] != valid[0]["backup_id"]),
            key=lambda b: b.get("created_at", ""))
        kept_count = len(reasons)
        for b in deletable:
            if projected <= int(max_bytes) or kept_count <= keep_minimum:
                break
            delete.append({"backup_id": b["backup_id"],
                           "backup_dir": b["backup_dir"],
                           "bytes": b.get("stored_bytes", 0),
                           "reason": "over max_total_bytes budget"})
            projected -= b.get("stored_bytes", 0)
            kept_count -= 1
            del reasons[b["backup_id"]]

    return {
        "keep": [{"backup_id": bid, "reasons": rs}
                 for bid, rs in sorted(reasons.items())],
        "delete": delete,
        "projected_bytes": projected,
        "valid_count": len(valid),
    }


def prune_backups(dest, policy, apply=False):
    """Return the retention plan; delete only when *apply* is True."""
    plan = retention_plan(dest, policy)
    plan["applied"] = False
    if apply:
        for item in plan["delete"]:
            target = Path(item["backup_dir"])
            if target.is_dir():
                shutil.rmtree(target)
        plan["applied"] = True
    return plan


# --------------------------------------------------------------------------- #
# Storage inspection (real system data only)
# --------------------------------------------------------------------------- #
def _run_json(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise BackupError(f"{' '.join(cmd)} failed: {proc.stderr.strip()[:300]}")
    return json.loads(proc.stdout)


def storage_info():
    """Block devices (lsblk) and mounted filesystems (df). Every value comes
    from the running system; failures are reported, not invented around."""
    info = {"devices": None, "devices_error": None,
            "mounts": [], "mounts_error": None}
    if shutil.which("lsblk"):
        try:
            info["devices"] = _run_json([
                "lsblk", "-J", "-o",
                "NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINTS,RM,MODEL,VENDOR"])
        except Exception as exc:  # noqa: BLE001 - reported, not hidden
            info["devices_error"] = str(exc)
    else:
        info["devices_error"] = "lsblk not found on this system"
    if shutil.which("df"):
        try:
            proc = subprocess.run(["df", "-P", "-k"], capture_output=True,
                                  text=True, timeout=30)
            if proc.returncode == 0:
                lines = proc.stdout.strip().splitlines()[1:]
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 6:
                        info["mounts"].append({
                            "filesystem": parts[0],
                            "size_kb": int(parts[1]),
                            "used_kb": int(parts[2]),
                            "available_kb": int(parts[3]),
                            "use_percent": parts[4],
                            "mountpoint": " ".join(parts[5:]),
                        })
            else:
                info["mounts_error"] = proc.stderr.strip()[:300]
        except Exception as exc:  # noqa: BLE001
            info["mounts_error"] = str(exc)
    return info


def destination_info(path):
    p = Path(path)
    info = {"path": str(p), "exists": p.is_dir(),
            "is_backup_destination": (p / STATE_NAME).exists() or
            bool(list_backups(p)) if p.is_dir() else False}
    if p.is_dir():
        usage = shutil.disk_usage(p)
        info.update({"total_bytes": usage.total, "used_bytes": usage.used,
                     "free_bytes": usage.free})
        info["backup_count"] = len(list_backups(p))
        info["backup_bytes"] = sum(
            b.get("stored_bytes", 0) for b in list_backups(p))
    return info


# --------------------------------------------------------------------------- #
# Btrfs snapshots (only when the root filesystem really is Btrfs)
# --------------------------------------------------------------------------- #
_BTRFS_MAGIC = 0x9123683E


def fs_type(path="/"):
    """Filesystem type at *path* via findmnt, falling back to statvfs magic."""
    if shutil.which("findmnt"):
        try:
            proc = subprocess.run(
                ["findmnt", "-n", "-o", "FSTYPE", "--target", str(path)],
                capture_output=True, text=True, timeout=15)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip().splitlines()[0].strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        magic = os.statvfs(str(path)).f_type
    except OSError:
        return "unknown"
    known = {_BTRFS_MAGIC: "btrfs", 0xEF53: "ext4", 0x58465342: "xfs",
             0x2FC12FC1: "overlay"}
    return known.get(magic, f"unknown(0x{magic:x})")


def btrfs_snapshot_status(path="/"):
    fstype = fs_type(path)
    have_btrfs = shutil.which("btrfs") is not None
    supported = fstype == "btrfs" and have_btrfs
    if supported:
        reason = "Root filesystem is Btrfs and the btrfs-progs tools are installed."
    elif fstype != "btrfs":
        reason = (f"Root filesystem is '{fstype}', not Btrfs. Btrfs snapshots "
                  "are unavailable; use personal/config backups (rsync/Borg) "
                  "instead. No system files were copied blindly.")
    else:
        reason = "Root is Btrfs but the 'btrfs' tool is not installed."
    return {"supported": supported, "filesystem": fstype,
            "btrfs_tool": have_btrfs, "reason": reason}


def _require_btrfs_root():
    status = btrfs_snapshot_status("/")
    if not status["supported"]:
        raise UnsupportedError(status["reason"])
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise BackupError(
            "Btrfs snapshot operations require administrator privileges "
            "(run with sudo/pkexec).")
    return status


def create_btrfs_snapshot(dest_subvolume):
    _require_btrfs_root()
    dest = Path(dest_subvolume)
    if dest.exists():
        raise BackupError(f"Snapshot destination already exists: {dest}")
    proc = subprocess.run(["btrfs", "subvolume", "snapshot", "-r", "/", str(dest)],
                          capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise BackupError(f"btrfs snapshot failed: {proc.stderr.strip()[:500]}")
    return {"created": str(dest), "read_only": True, "created_at": now_iso()}


def list_btrfs_snapshots():
    _require_btrfs_root()
    proc = subprocess.run(["btrfs", "subvolume", "list", "/"],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise BackupError(f"btrfs subvolume list failed: {proc.stderr.strip()[:500]}")
    return {"raw": proc.stdout.strip(), "filesystems": fs_type("/")}


def delete_btrfs_snapshot(path):
    _require_btrfs_root()
    target = Path(path)
    if not str(target).startswith("/"):
        raise BackupError("Snapshot path must be absolute.")
    proc = subprocess.run(["btrfs", "subvolume", "delete", str(target)],
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise BackupError(f"btrfs delete failed: {proc.stderr.strip()[:500]}")
    return {"deleted": str(target)}


# --------------------------------------------------------------------------- #
# Scheduling
# --------------------------------------------------------------------------- #
_WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
FREQUENCIES = ("manual", "daily", "weekly", "monthly", "custom")


def _parse_hhmm(text, default=(2, 0)):
    try:
        h, m = str(text or "02:00").split(":")[:2]
        return int(h) % 24, int(m) % 60
    except (ValueError, IndexError):
        return default


def _add_months(dt, months):
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def _interval_delta(profile):
    freq = profile.get("frequency", "daily")
    if freq == "daily":
        return timedelta(days=1)
    if freq == "weekly":
        return timedelta(days=7)
    if freq == "monthly":
        return None  # calendar months handled separately
    if freq == "custom":
        days = int(profile.get("interval_days", 1) or 1)
        return timedelta(days=max(days, 1))
    return None


def next_run(profile, last_success_iso, now=None):
    """Next scheduled run (aware UTC datetime) or None for manual profiles."""
    freq = profile.get("frequency", "daily")
    if freq == "manual":
        return None
    now = now or datetime.now(timezone.utc)
    hh, mm = _parse_hhmm(profile.get("time", "02:00"))
    last = _parse_iso(last_success_iso)
    if last is None:
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if freq == "weekly":
            want = _WEEKDAYS.get(str(profile.get("weekday", "sun")).lower(), 6)
            delta = (want - candidate.weekday()) % 7
            candidate += timedelta(days=delta)
            if candidate <= now:
                candidate += timedelta(days=7)
            return candidate
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate
    if freq == "monthly":
        nxt = _add_months(last, 1)
    else:
        nxt = last + (_interval_delta(profile) or timedelta(days=1))
    nxt = nxt.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if nxt <= last:  # time-of-day adjustment moved it backwards
        nxt += timedelta(days=1)
    return nxt


def is_due(profile, last_success_iso, now=None):
    if not profile.get("enabled", True):
        return False
    if profile.get("frequency", "daily") == "manual":
        return False
    now = now or datetime.now(timezone.utc)
    nxt = next_run(profile, last_success_iso, now)
    if nxt is None:
        return False
    if _parse_iso(last_success_iso) is None:
        # Never backed up: due once today's scheduled time has passed.
        hh, mm = _parse_hhmm(profile.get("time", "02:00"))
        today = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if profile.get("frequency") == "weekly":
            return now >= today
        return now >= today
    return now >= nxt


def load_config(path):
    path = Path(path)
    if not path.is_file():
        return {"schema": SCHEMA_VERSION, "profiles": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("profiles", [])
    return data


def save_config(path, config):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(path, config)


def _load_json_file(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def run_due_profiles(config_path, state_path, progress=None):
    """Run every enabled, due profile once. This is what the systemd timer
    service executes; it does not depend on any desktop session being open.
    Returns per-profile results (failures recorded, never hidden)."""
    config = load_config(config_path)
    state = _load_json_file(state_path, {"profiles": {}})
    state.setdefault("profiles", {})
    results = []
    for profile in config.get("profiles", []):
        name = profile.get("name", "unnamed")
        entry = state["profiles"].setdefault(name, {})
        if not profile.get("enabled", True):
            results.append({"profile": name, "status": "disabled"})
            continue
        if not is_due(profile, entry.get("last_success")):
            results.append({"profile": name, "status": "not-due",
                            "next_run": (lambda n: n.isoformat() if n else None)(
                                next_run(profile, entry.get("last_success")))})
            continue
        entry["last_attempt"] = now_iso()
        try:
            manifest = create_backup(
                profile.get("sources", []), profile["destination"],
                backup_type=profile.get("type", "personal"),
                engine=profile.get("engine", "auto"),
                label=profile.get("label", name),
                progress=progress, scope=profile.get("scope"))
            entry["last_success"] = manifest["created_at"]
            entry["last_status"] = "success"
            entry["last_backup_id"] = manifest["backup_id"]
            entry.pop("last_error", None)
            retention = profile.get("retention")
            if retention:
                prune_backups(profile["destination"], retention, apply=True)
            results.append({"profile": name, "status": "success",
                            "backup_id": manifest["backup_id"]})
        except Exception as exc:  # noqa: BLE001 - recorded per profile
            entry["last_status"] = "failed"
            entry["last_error"] = str(exc)
            results.append({"profile": name, "status": "failed",
                            "error": str(exc)})
        _atomic_write_json(state_path, state)
    return results
