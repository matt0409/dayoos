"""Tests for the Dayo Backup engine.

These run against a real (temporary) filesystem: backups are really copied,
manifests really hashed, corruption really detected, restores really applied.
The rsync backend is exercised through a stub ``rsync`` executable placed on
PATH (the sandbox/CI may not ship rsync); the stub implements the subset of
rsync behaviour the engine uses (--relative copies + progress2 lines), so the
engine's command construction, progress parsing and error handling are tested
without depending on a system rsync.  Borg tests assert honest unavailability
when the binary is absent.
"""

import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]
        / "usr" / "lib" / "python3" / "dist-packages"),
)

from dayo_backup import engine as eng  # noqa: E402
from dayo_backup import borg_engine as borg  # noqa: E402


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode()
    path.write_bytes(data)
    return path


class EngineTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-backup-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.tmp / "home"
        self.docs = self.home / "Documents"
        write(self.docs / "notes.txt", "hello notes\n")
        write(self.docs / "sub" / "deep.txt", "nested-data")
        write(self.home / "Pictures" / "a.bin", b"\x00\x01\x02binary")
        os.symlink("notes.txt", self.docs / "link.txt")
        self.dest = self.tmp / "backups"

    def create(self, **kw):
        kw.setdefault("engine", "copy")
        return eng.create_backup(
            [str(self.docs), str(self.home / "Pictures")], str(self.dest), **kw)

    # -- creation / manifest ---------------------------------------------- #
    def test_create_backup_manifest_and_hashes(self):
        manifest = self.create(label="unit")
        self.assertEqual(manifest["status"], "complete")
        self.assertEqual(manifest["engine"], "copy")
        self.assertFalse(manifest["encrypted"])
        paths = {f["path"] for f in manifest["files"]}
        self.assertEqual(len(paths), 4)  # notes, deep, a.bin, symlink
        by_path = {f["path"]: f for f in manifest["files"]}
        notes = by_path[[p for p in paths if p.endswith("notes.txt")][0]]
        self.assertEqual(
            notes["sha256"],
            eng.sha256_file(self.docs / "notes.txt"))
        # Stored layout mirrors the absolute source paths.
        stored = Path(manifest["backup_dir"]) / notes["path"]
        self.assertEqual(stored.read_bytes(), b"hello notes\n")
        # Listed as a valid backup; state file recorded.
        listed = eng.list_backups(str(self.dest))
        self.assertEqual([b["backup_id"] for b in listed],
                         [manifest["backup_id"]])
        state = json.loads((self.dest / "state.json").read_text())
        self.assertEqual(state["last_backup_id"], manifest["backup_id"])

    def test_create_into_source_refused(self):
        with self.assertRaises(eng.BackupError):
            eng.create_backup([str(self.home)], str(self.home / "inner"),
                              engine="copy")

    def test_missing_source_refused(self):
        with self.assertRaises(eng.BackupError):
            eng.create_backup([str(self.tmp / "nope")], str(self.dest),
                              engine="copy")

    def test_insufficient_space_refused_before_copy(self):
        original = eng.available_bytes
        eng.available_bytes = lambda path: 1
        try:
            with self.assertRaises(eng.InsufficientSpaceError):
                self.create()
        finally:
            eng.available_bytes = original
        self.assertEqual(eng.list_backups(str(self.dest)), [])

    def test_cancelled_backup_is_never_complete(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(eng.CancelledError):
            self.create(cancel_event=cancel)
        self.assertEqual(eng.list_backups(str(self.dest)), [])
        partials = eng.list_backups(str(self.dest), include_incomplete=True)
        self.assertTrue(partials)
        self.assertEqual(partials[0]["status"], "incomplete")
        self.assertTrue(partials[0]["partial"])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0,
                     "permission bits do not restrict root")
    def test_unreadable_file_fails_backup_not_marked_complete(self):
        secret = write(self.docs / "secret.txt", "shh")
        secret.chmod(0)
        try:
            with self.assertRaises(eng.BackupError):
                self.create()
        finally:
            secret.chmod(0o644)
        self.assertEqual(eng.list_backups(str(self.dest)), [])

    def test_destination_lock_blocks_second_backup(self):
        with eng._FileLock(str(self.dest)):
            with self.assertRaises(eng.BackupError):
                self.create()

    # -- verification ------------------------------------------------------ #
    def test_verify_ok_then_detects_corruption(self):
        manifest = self.create()
        report = eng.verify_backup(manifest["backup_dir"])
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["checked"], 4)

        victim = [f for f in manifest["files"]
                  if f["path"].endswith("notes.txt")][0]
        stored = Path(manifest["backup_dir"]) / victim["path"]
        data = bytearray(stored.read_bytes())
        data[0] ^= 0xFF
        stored.write_bytes(bytes(data))

        report = eng.verify_backup(manifest["backup_dir"])
        self.assertFalse(report["ok"])
        self.assertEqual(report["failures"][0]["path"], victim["path"])
        # Restore must refuse a corrupt backup.
        with self.assertRaises(eng.IntegrityError):
            eng.restore_backup(manifest["backup_dir"], str(self.tmp / "out"))

    # -- restore ----------------------------------------------------------- #
    def test_restore_all_preserves_content_and_symlink(self):
        manifest = self.create()
        target = self.tmp / "restore-target"
        result = eng.restore_backup(manifest["backup_dir"], str(target))
        self.assertEqual(len(result["restored"]), 4)
        base = target / str(self.docs).lstrip("/")
        self.assertEqual((base / "notes.txt").read_text(), "hello notes\n")
        self.assertEqual((base / "sub" / "deep.txt").read_text(), "nested-data")
        self.assertTrue((base / "link.txt").is_symlink())
        self.assertEqual(os.readlink(base / "link.txt"), "notes.txt")

    def test_restore_selection_file_and_directory(self):
        manifest = self.create()
        target = self.tmp / "sel-target"
        result = eng.restore_backup(
            manifest["backup_dir"], str(target),
            selection=[str(self.docs / "notes.txt"),
                       str(self.home / "Pictures")])
        restored = set(result["restored"])
        self.assertTrue(any(p.endswith("notes.txt") for p in restored))
        self.assertTrue(any(p.endswith("a.bin") for p in restored))
        self.assertFalse(any(p.endswith("deep.txt") for p in restored))

    def test_restore_selection_traversal_refused(self):
        manifest = self.create()
        with self.assertRaises(eng.BackupError):
            eng.restore_backup(manifest["backup_dir"], str(self.tmp / "t"),
                               selection=["../etc/passwd"])

    def test_restore_conflicts_skip_and_overwrite_with_safety(self):
        manifest = self.create()
        target = self.tmp / "conflict-target"
        eng.restore_backup(manifest["backup_dir"], str(target))
        notes_target = target / str(self.docs).lstrip("/") / "notes.txt"
        notes_target.write_text("USER EDIT - DO NOT LOSE\n")

        # No decision -> ConflictError, nothing touched.
        with self.assertRaises(eng.ConflictError) as ctx:
            eng.restore_backup(manifest["backup_dir"], str(target))
        self.assertTrue(ctx.exception.conflicts)
        self.assertEqual(notes_target.read_text(), "USER EDIT - DO NOT LOSE\n")

        # Skip conflicts -> user edit preserved.
        result = eng.restore_backup(manifest["backup_dir"], str(target),
                                    skip_conflicts=True)
        self.assertIn(result["skipped_conflicts"][0],
                      [p for p in result["conflicts"]])
        self.assertEqual(notes_target.read_text(), "USER EDIT - DO NOT LOSE\n")

        # Overwrite -> safety copy holds the user edit, backup content restored.
        result = eng.restore_backup(manifest["backup_dir"], str(target),
                                    overwrite=True)
        self.assertEqual(notes_target.read_text(), "hello notes\n")
        safety = Path(result["safety_dir"]) / str(self.docs).lstrip("/") / "notes.txt"
        self.assertEqual(safety.read_text(), "USER EDIT - DO NOT LOSE\n")

    # -- deletion & retention ---------------------------------------------- #
    def test_delete_last_valid_refused_unless_explicit(self):
        manifest = self.create()
        with self.assertRaises(eng.BackupError):
            eng.delete_backup(str(self.dest), manifest["backup_id"])
        self.assertTrue((Path(manifest["backup_dir"])).exists())
        eng.delete_backup(str(self.dest), manifest["backup_id"],
                          allow_last=True)
        self.assertFalse(Path(manifest["backup_dir"]).exists())

    def _backdate(self, manifest, days_ago):
        path = Path(manifest["backup_dir"]) / "MANIFEST.json"
        data = json.loads(path.read_text())
        when = datetime.now(timezone.utc) - timedelta(days=days_ago)
        data["created_at"] = when.isoformat(timespec="seconds")
        path.write_text(json.dumps(data))

    def test_retention_plan_and_prune(self):
        manifests = []
        for i in range(5):
            m = self.create(label=f"r{i}")
            self._backdate(m, days_ago=4 - i)  # oldest .. newest
            manifests.append(m)
        newest_id = manifests[-1]["backup_id"]
        policy = {"keep_last": 1, "keep_daily": 2, "keep_weekly": 0,
                  "keep_monthly": 0, "keep_minimum": 1}
        plan = eng.prune_backups(str(self.dest), policy, apply=False)
        self.assertFalse(plan["applied"])
        self.assertTrue(plan["delete"])
        # Dry run deleted nothing.
        self.assertEqual(len(eng.list_backups(str(self.dest))), 5)
        eng.prune_backups(str(self.dest), policy, apply=True)
        remaining = [b["backup_id"] for b in eng.list_backups(str(self.dest))]
        self.assertIn(newest_id, remaining)
        self.assertLess(len(remaining), 5)

    def test_retention_never_deletes_only_valid_backup(self):
        manifest = self.create()
        self._backdate(manifest, days_ago=10)
        policy = {"keep_last": 0, "keep_daily": 0, "keep_weekly": 0,
                  "keep_monthly": 0, "keep_minimum": 1}
        plan = eng.retention_plan(str(self.dest), policy)
        self.assertEqual(plan["delete"], [])
        self.assertEqual(plan["keep"][0]["backup_id"], manifest["backup_id"])

    # -- scheduling ---------------------------------------------------------- #
    def test_next_run_and_due(self):
        now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)  # Sunday
        daily = {"frequency": "daily", "time": "02:00", "enabled": True}
        nxt = eng.next_run(daily, "2026-12-26T02:00:00+00:00", now)
        self.assertEqual(nxt, datetime(2026, 12, 27, 2, 0, tzinfo=timezone.utc))
        self.assertTrue(eng.is_due(daily, "2026-12-26T02:00:00+00:00", now))
        self.assertFalse(eng.is_due(daily, "2026-12-27T02:05:00+00:00", now))

        weekly = {"frequency": "weekly", "time": "03:00",
                  "weekday": "sun", "enabled": True}
        nxt = eng.next_run(weekly, None, now)
        self.assertEqual(nxt.weekday(), 6)  # next Sunday
        self.assertGreater(nxt, now)

        monthly = {"frequency": "monthly", "time": "04:00", "enabled": True}
        nxt = eng.next_run(monthly, "2026-01-31T04:00:00+00:00", now)
        self.assertEqual((nxt.year, nxt.month, nxt.day), (2026, 2, 28))

        manual = {"frequency": "manual", "enabled": True}
        self.assertIsNone(eng.next_run(manual, None, now))
        self.assertFalse(eng.is_due(manual, None, now))
        disabled = {"frequency": "daily", "time": "00:00", "enabled": False}
        self.assertFalse(eng.is_due(disabled, None, now))

    def test_run_due_profiles_end_to_end(self):
        config_path = self.tmp / "backup.json"
        state_path = self.tmp / "state.json"
        config = {"schema": 1, "profiles": [{
            "name": "daily-docs", "type": "personal", "engine": "copy",
            "destination": str(self.dest), "sources": [str(self.docs)],
            "frequency": "daily", "time": "00:00", "enabled": True,
            "retention": {"keep_last": 3, "keep_daily": 7, "keep_weekly": 4,
                          "keep_monthly": 6, "keep_minimum": 1},
        }]}
        eng.save_config(str(config_path), config)
        results = eng.run_due_profiles(str(config_path), str(state_path))
        self.assertEqual(results[0]["status"], "success")
        self.assertEqual(len(eng.list_backups(str(self.dest))), 1)
        state = json.loads(state_path.read_text())
        self.assertEqual(state["profiles"]["daily-docs"]["last_status"],
                         "success")
        # Immediately afterwards: not due again.
        results = eng.run_due_profiles(str(config_path), str(state_path))
        self.assertEqual(results[0]["status"], "not-due")
        self.assertTrue(results[0]["next_run"])

    # -- storage / capability honesty --------------------------------------- #
    def test_storage_info_is_real(self):
        info = eng.storage_info()
        # df exists on any sane Linux; mounts must be non-empty and real.
        self.assertTrue(info["mounts"])
        for m in info["mounts"]:
            self.assertIn("mountpoint", m)
            self.assertGreater(m["size_kb"], 0)

    def test_destination_info_missing_path(self):
        info = eng.destination_info(str(self.tmp / "does-not-exist"))
        self.assertFalse(info["exists"])

    def test_btrfs_status_honest_on_non_btrfs(self):
        status = eng.btrfs_snapshot_status("/")
        if status["filesystem"] != "btrfs" or not status["btrfs_tool"]:
            self.assertFalse(status["supported"])
            with self.assertRaises(eng.BackupError):
                eng.create_btrfs_snapshot(str(self.tmp / "snap"))

    @unittest.skipIf(borg.borg_available(), "borg installed: unavailability N/A")
    def test_borg_unavailable_is_reported_honestly(self):
        status = borg.borg_status(None)
        self.assertFalse(status["available"])
        with self.assertRaises(borg.BorgUnavailableError):
            borg.borg_create(str(self.tmp / "repo"), [str(self.docs)], "pw")

    # -- rsync backend ------------------------------------------------------- #
    def test_rsync_command_and_progress_parsing(self):
        cmd = eng.rsync_command(["/home/u/Documents"], "/dest/data")
        self.assertIn("--relative", cmd)
        self.assertEqual(cmd[-1], "/dest/data/")
        self.assertEqual(eng.parse_rsync_progress("     1,234,567  42%  100.00kB/s"),
                         (1234567, 42))
        self.assertIsNone(eng.parse_rsync_progress("sending incremental file list"))

    def test_rsync_backend_with_stub_binary(self):
        stub_dir = self.tmp / "stubbin"
        stub_dir.mkdir()
        stub = stub_dir / "rsync"
        stub.write_text(
            "#!/usr/bin/env python3\n"
            "import os, shutil, sys\n"
            "args = sys.argv[1:]\n"
            "dest = args[-1]\n"
            "sources = [a for a in args if not a.startswith('-') and a != dest]\n"
            "total = 0\n"
            "for src in sources:\n"
            "    d = os.path.join(dest, src.lstrip('/'))\n"
            "    if os.path.isdir(src) and not os.path.islink(src):\n"
            "        shutil.copytree(src, d, symlinks=True, dirs_exist_ok=True)\n"
            "    else:\n"
            "        os.makedirs(os.path.dirname(d), exist_ok=True)\n"
            "        shutil.copy2(src, d, follow_symlinks=False)\n"
            "    total += 1024\n"
            "    print(f'{total:,} 100%  1.00MB/s', flush=True)\n"
        )
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{stub_dir}:{old_path}"
        try:
            manifest = eng.create_backup(
                [str(self.docs)], str(self.dest), engine="rsync",
                label="stub-rsync")
        finally:
            os.environ["PATH"] = old_path
        self.assertEqual(manifest["engine"], "rsync")
        self.assertEqual(manifest["status"], "complete")
        report = eng.verify_backup(manifest["backup_dir"])
        self.assertTrue(report["ok"], report)

    # -- config scope -------------------------------------------------------- #
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0,
                     "running as root")
    def test_system_config_requires_admin(self):
        with self.assertRaises(eng.BackupError) as ctx:
            eng.create_backup(["/etc/hosts"], str(self.dest),
                              backup_type="config", scope="system",
                              engine="copy")
        self.assertIn("administrator", str(ctx.exception))


class BorgStubTestCase(unittest.TestCase):
    """Exercise the Borg adapter against a stub `borg` executable.

    This validates Dayo's Borg orchestration (command construction,
    environment passphrase handling, sidecar manifests, extract-to-staging
    restore).  It does NOT validate real Borg cryptography/storage — that
    requires the borgbackup package, unavailable in this sandbox.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-borg-stub-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.docs = self.tmp / "Documents"
        write(self.docs / "borg.txt", "borg-stub-data")
        self.stub_dir = self.tmp / "stubbin"
        self.stub_dir.mkdir()
        stub = self.stub_dir / "borg"
        stub.write_text('''#!/usr/bin/env python3
import io, json, os, sys, tarfile
from pathlib import Path

cmd = sys.argv[1]
args = sys.argv[2:]

def meta_path(repo):
    return Path(repo) / "archives.json"

def load_meta(repo):
    p = meta_path(repo)
    return json.loads(p.read_text()) if p.exists() else {}

def save_meta(repo, meta):
    Path(repo).mkdir(parents=True, exist_ok=True)
    meta_path(repo).write_text(json.dumps(meta))

if cmd == "--version":
    print("borg 1.4.0 (stub)")
elif cmd == "init":
    repo = args[-1]
    Path(repo).mkdir(parents=True, exist_ok=True)
    save_meta(repo, {})
    print("Initialized repository")
elif cmd == "info":
    target = [a for a in args if not a.startswith("-")][-1]
    if "::" in target:
        repo, arch = target.split("::", 1)
        meta = load_meta(repo)
        if arch not in meta:
            sys.exit(2)
        print(json.dumps({"repository": {"location": repo}, "cache": {}}))
    else:
        if not Path(target).exists():
            sys.exit(2)
        print(json.dumps({"repository": {"location": target}, "cache": {}}))
elif cmd == "create":
    filt = [a for a in args if not a.startswith("-")]
    repo, arch = filt[0].split("::", 1)
    sources = filt[1:]
    buf = Path(repo) / f"{arch}.tar.gz"
    Path(repo).mkdir(parents=True, exist_ok=True)
    with tarfile.open(buf, "w:gz") as tf:
        for src in sources:
            tf.add(src, arcname=Path(src).as_posix().lstrip("/"))
    meta = load_meta(repo)
    meta[arch] = {"archive": arch, "time": "2026-12-27T00:00:00",
                  "size": buf.stat().st_size}
    save_meta(repo, meta)
    print("Creating archive... 100%")
elif cmd == "list":
    repo = [a for a in args if not a.startswith("-")][-1]
    meta = load_meta(repo)
    print(json.dumps({"archives": list(meta.values())}))
elif cmd == "check":
    print("Repository checked")
elif cmd == "extract":
    filt = [a for a in args if not a.startswith("-")]
    repo, arch = filt[0].split("::", 1)
    paths = [p.lstrip("/") for p in filt[1:]]
    with tarfile.open(Path(repo) / f"{arch}.tar.gz") as tf:
        for member in tf.getmembers():
            if paths and not any(member.name == p or
                                  member.name.startswith(p + "/")
                                  for p in paths):
                continue
            f = tf.extractfile(member)
            dest = Path(os.getcwd()) / member.name
            if member.isdir():
                dest.mkdir(parents=True, exist_ok=True)
            elif f is not None:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(f.read())
    print("Extracted")
elif cmd == "key":
    print("STUB-RECOVERY-KEY")
else:
    print(f"stub borg: unhandled {cmd}", file=sys.stderr)
    sys.exit(2)
''')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP)
        self._old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{self.stub_dir}:{self._old_path}"
        self.addCleanup(self._restore_path)
        self.repo = str(self.tmp / "repo.borg")

    def _restore_path(self):
        os.environ["PATH"] = self._old_path

    def test_borg_adapter_end_to_end_with_stub(self):
        init = borg.borg_init(self.repo, "test-passphrase")
        self.assertTrue(init["created"])
        manifest = borg.borg_create(
            self.repo, [str(self.docs)], "test-passphrase", label="stub")
        self.assertTrue(manifest["encrypted"])
        self.assertEqual(manifest["engine"], "borg")
        self.assertTrue(Path(manifest["manifest_path"]).is_file())

        archives = borg.borg_list(self.repo, "test-passphrase")
        self.assertEqual(len(archives), 1)

        check = borg.borg_check(self.repo, "test-passphrase")
        self.assertTrue(check["ok"])

        target = self.tmp / "restored"
        result = borg.borg_extract(
            self.repo, manifest["borg_archive"], str(target),
            "test-passphrase")
        self.assertEqual(len(result["restored"]), 1)
        restored = target / str(self.docs).lstrip("/") / "borg.txt"
        self.assertEqual(restored.read_text(), "borg-stub-data")

        key_file = self.tmp / "recovery.key"
        out = borg.borg_key_export(self.repo, str(key_file), "test-passphrase")
        self.assertIn("STUB-RECOVERY-KEY", key_file.read_text())
        self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600)
        self.assertIn("separate", out["warning"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
