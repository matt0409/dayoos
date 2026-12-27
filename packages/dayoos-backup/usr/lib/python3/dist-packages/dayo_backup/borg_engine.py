"""BorgBackup adapter: encrypted, deduplicated, compressed snapshot backups.

Borg (``borgbackup`` on Debian) is the only encryption-capable engine Dayo
uses, because Borg itself provides authenticated encryption, compression and
deduplication -- Dayo invents no cryptography of its own.  If the ``borg``
binary is absent every function says so plainly instead of pretending.

Passphrase handling: the passphrase is taken from the caller's environment
(``DAYO_BACKUP_PASSPHRASE``) or an interactive prompt performed by the CLI and
passed to the child process only through its environment.  It is never written
to disk, logs, manifests or argv by Dayo.  The Borg repository key lives where
Borg puts it (by default ``~/.config/borg/security/`` for repokey mode the key
is stored in the repository itself and protected by the passphrase); users are
instructed to export a recovery key (``borg key export``) -- losing both the
passphrase and the key means the encrypted backups cannot be recovered, and
the UI/CLI say exactly that.
"""

from __future__ import annotations

import getpass
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import engine as eng

MANIFEST_DIR_SUFFIX = ".dayo-manifests"


class BorgUnavailableError(eng.BackupError):
    pass


def borg_available():
    return shutil.which("borg") is not None


def borg_version():
    if not borg_available():
        return None
    proc = subprocess.run(["borg", "--version"], capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def _env(passphrase):
    env = dict(os.environ)
    if passphrase:
        env["BORG_PASSPHRASE"] = passphrase
    env.setdefault("BORG_RELOCATED_REPO_ACCESS_IS_OK", "yes")
    return env


def _run(args, passphrase, cwd=None, progress=None, cancel_event=None):
    proc = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env=_env(passphrase), cwd=cwd, bufsize=1)
    lines = []
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            eng._check_cancel(cancel_event)
            lines.append(line.rstrip("\n"))
            if progress is not None:
                text = line.strip()
                if text:
                    eng._emit(progress, {"type": "progress", "current": text,
                                         "percent": None})
        rc = proc.wait()
        proc.stdout.close()
    except eng.CancelledError:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise
    if rc != 0:
        tail = "\n".join(lines[-15:])
        raise eng.BackupError(f"{args[0]} {' '.join(args[1:2])} failed (exit {rc}):\n{tail}")
    return "\n".join(lines)


def prompt_passphrase(confirm=False):
    """Interactive passphrase prompt (never echoes, never stores)."""
    pw = getpass.getpass("Backup passphrase: ")
    if confirm and pw:
        if getpass.getpass("Confirm passphrase: ") != pw:
            raise eng.BackupError("Passphrases do not match.")
    return pw


def resolve_passphrase(passphrase=None, confirm=False):
    if passphrase:
        return passphrase
    env_pw = os.environ.get("DAYO_BACKUP_PASSPHRASE")
    if env_pw:
        return env_pw
    if not _is_interactive():
        raise eng.BackupError(
            "Encrypted Borg backups need a passphrase: set "
            "DAYO_BACKUP_PASSPHRASE in the environment or run interactively.")
    return prompt_passphrase(confirm=confirm)


def _is_interactive():
    return sys_stdin_is_tty()


def sys_stdin_is_tty():
    import sys
    return sys.stdin.isatty()


def repo_initialized(repo, passphrase):
    if not borg_available():
        return False
    proc = subprocess.run(["borg", "info", "--json", str(repo)],
                          capture_output=True, text=True, env=_env(passphrase))
    return proc.returncode == 0


def borg_init(repo, passphrase, encryption="repokey-blake2"):
    """Initialize an encrypted Borg repository. Encryption mode is Borg's;
    ``repokey-blake2`` keeps the (passphrase-protected) key in the repo."""
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed. Install borgbackup "
            "(apt install borgbackup) or use an unencrypted rsync/copy backup.")
    repo = Path(repo)
    repo.parent.mkdir(parents=True, exist_ok=True)
    if repo.exists():
        if repo_initialized(repo, passphrase):
            return {"repo": str(repo), "created": False}
        raise eng.BackupError(f"Path exists but is not a Borg repository: {repo}")
    _run(["borg", "init", "--encryption", encryption, str(repo)], passphrase)
    return {"repo": str(repo), "created": True, "encryption": encryption}


def _manifests_dir(repo):
    repo = Path(repo)
    return repo.parent / (repo.name + MANIFEST_DIR_SUFFIX)


def borg_create(repo, sources, passphrase, label="", progress=None,
                cancel_event=None):
    """Create an encrypted Borg archive and a Dayo sidecar manifest."""
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed; encrypted backups unavailable.")
    archive_id = eng.new_backup_id(label or "borg")
    archive = f"dayo-{archive_id}"
    repo = Path(repo)
    repo.parent.mkdir(parents=True, exist_ok=True)
    eng._check_space(repo.parent, eng.tree_size(sources)[0])
    out = _run(["borg", "create", "--progress", "--stats",
                f"{repo}::{archive}",
                *[str(s) for s in sources]],
               passphrase, progress=progress, cancel_event=cancel_event)
    # Sidecar Dayo manifest records provenance + Borg's own info JSON.
    info = None
    try:
        raw = _run(["borg", "info", "--json", f"{repo}::{archive}"], passphrase)
        info = json.loads(raw)
    except Exception:  # noqa: BLE001 - archive exists regardless; noted below
        info = None
    manifest = {
        "schema": eng.SCHEMA_VERSION,
        "backup_id": archive_id,
        "type": "borg-archive",
        "engine": "borg",
        "borg_version": borg_version(),
        "created_at": eng.now_iso(),
        "sources": [str(s) for s in sources],
        "status": "complete",
        "encrypted": True,
        "borg_archive": archive,
        "borg_repo": str(repo),
        "borg_info": info,
        "borg_create_output": out[-2000:],
    }
    mdir = _manifests_dir(repo)
    mdir.mkdir(parents=True, exist_ok=True)
    eng._atomic_write_json(mdir / f"{archive_id}.json", manifest)
    manifest["manifest_path"] = str(mdir / f"{archive_id}.json")
    return manifest


def borg_list(repo, passphrase):
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed; cannot list Borg archives.")
    raw = _run(["borg", "list", "--json", str(repo)], passphrase)
    data = json.loads(raw) if raw.strip() else {"archives": []}
    return data.get("archives", [])


def borg_check(repo, passphrase, verify_data=False):
    """Repository integrity check. ``verify_data`` additionally re-reads and
    verifies all stored data (slow, thorough) via Borg's own checks."""
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed; cannot check Borg archives.")
    args = ["borg", "check", "--progress"]
    if verify_data:
        args.append("--verify-data")
    args.append(str(repo))
    out = _run(args, passphrase)
    return {"ok": True, "verify_data": verify_data, "output": out[-2000:],
            "checked_at": eng.now_iso()}


def borg_extract(repo, archive, target, passphrase, paths=None, progress=None,
                 cancel_event=None, overwrite=False, skip_conflicts=False,
                 make_safety=True):
    """Extract a Borg archive (optionally selected paths) through Dayo's
    staging + conflict/safety restore path, so overwrites are never silent."""
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed; cannot restore Borg archives.")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dayo-restore-") as tmp:
        staging = Path(tmp) / "data"
        staging.mkdir()
        args = ["borg", "extract", "--progress", f"{repo}::{archive}"]
        if paths:
            args += [str(p) for p in paths]
        _run(args, passphrase, cwd=str(staging), progress=progress,
             cancel_event=cancel_event)
        rels = []
        for root, dirs, files in os.walk(staging):
            for name in files:
                rels.append((Path(root) / name).relative_to(staging).as_posix())
            for name in list(dirs):
                full = Path(root) / name
                if full.is_symlink():
                    rels.append(full.relative_to(staging).as_posix())
                    dirs.remove(name)
        if paths:
            wanted = set()
            for sel in paths:
                s = str(sel).lstrip("/")
                for rel in rels:
                    if rel == s or rel.startswith(s.rstrip("/") + "/"):
                        wanted.add(rel)
            rels = sorted(wanted)
        result = eng.apply_restore(staging, target, sorted(rels),
                                   overwrite=overwrite,
                                   skip_conflicts=skip_conflicts,
                                   make_safety=make_safety,
                                   progress=progress,
                                   cancel_event=cancel_event)
    result["borg_archive"] = archive
    return result


def borg_key_export(repo, out_path, passphrase):
    """Export the repository key (the recovery key) to a user-chosen file.
    Warn the caller to store it somewhere physically separate from the backup."""
    if not borg_available():
        raise BorgUnavailableError(
            "The 'borg' binary is not installed; cannot export the Borg key.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # borg writes the key to stdout with `borg key export REPO`
    proc = subprocess.run(["borg", "key", "export", str(repo)],
                          capture_output=True, text=True, env=_env(passphrase))
    if proc.returncode != 0:
        raise eng.BackupError(f"borg key export failed: {proc.stderr.strip()[:400]}")
    fd = os.open(str(out_path), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    try:
        os.write(fd, proc.stdout.encode())
    finally:
        os.close(fd)
    return {"key_file": str(out_path),
            "warning": "Store this recovery key somewhere separate from the "
                       "backup drive. Without the passphrase or this key, "
                       "encrypted backups cannot be recovered."}


def borg_status(repo, passphrase=None):
    """Honest capability report for the dashboard/checks pages."""
    available = borg_available()
    status = {"available": available, "version": borg_version(),
              "repo": str(repo) if repo else None,
              "initialized": False, "encrypted": None, "detail": None}
    if not available:
        status["detail"] = "borgbackup not installed on this system"
        return status
    if repo and Path(repo).exists():
        status["initialized"] = repo_initialized(repo, passphrase)
        if status["initialized"] and passphrase:
            try:
                raw = _run(["borg", "info", "--json", str(repo)], passphrase)
                info = json.loads(raw)
                status["encryption_mode"] = info.get("repository", {}).get("location") and \
                    info.get("cache", {}).get("encryption") or None
                # Borg reports encryption in the key block; surface only what
                # Borg itself prints.
                status["borg_info_keys"] = sorted(info.keys())
            except Exception as exc:  # noqa: BLE001
                status["detail"] = str(exc)
    return status
