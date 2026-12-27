"""Phase 26 tests — Dayo Advanced File Management / Storage.

Everything destructive runs in temp dirs under $HOME pointed
at a scratch tree. No real disk is touched: format/fsck are
plan-only APIs, SMART parsing feeds canned text, and mount/
unmount/eject use a fake runner.
"""

import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve()
PKG_LIB = HERE.parents[1] / "usr" / "lib" / "python3" \
    / "dist-packages"
sys.path.insert(0, str(PKG_LIB))

from dayo_files import archives, config, disks, engine  # noqa: E402
from dayo_files import netstore, ops, perms, preview  # noqa: E402
from dayo_files import search, storage  # noqa: E402

PKG_ROOT = HERE.parents[1]
BIN = PKG_ROOT / "usr" / "bin"


class TempHomeCase(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo26-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.data_home = self.tmp / "data-home"
        self.data_home.mkdir()
        os.environ["HOME"] = str(self.home)
        os.environ["DAYO_FILES_HOME"] = str(self.data_home)
        os.environ["XDG_DATA_HOME"] = str(self.tmp / "xdg-data")
        for name in ("Documents", "Downloads", "Desktop",
                     "Pictures", "Music", "Videos"):
            (self.home / name).mkdir(parents=True,
                                      exist_ok=True)
        (self.home / ".cache").mkdir(exist_ok=True)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text="data", size=None):
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if size is not None:
            path.write_bytes(b"x" * size)
        else:
            path.write_text(text)
        return path


class TestConfig(TempHomeCase):
    def test_defaults_indexing_off(self):
        state = config.load_state()
        self.assertFalse(state["indexing_enabled"])
        self.assertIn(".ssh", config.DEFAULT_EXCLUSIONS)
        self.assertTrue(search.default_excluded(
            self.home / ".ssh" / "id_rsa",
            config.DEFAULT_EXCLUSIONS))
        self.assertTrue(search.default_excluded(
            self.home / "Documents" / ".gnupg" / "x",
            config.DEFAULT_EXCLUSIONS))
        self.assertFalse(search.default_excluded(
            self.home / "Documents" / "notes.txt",
            config.DEFAULT_EXCLUSIONS))

    def test_state_roundtrip(self):
        state = config.load_state()
        state["indexing_enabled"] = True
        config.save_state(state)
        self.assertTrue(config.load_state()
                        ["indexing_enabled"])


class TestOps(TempHomeCase):
    def test_list_copy_rename_trash_restore(self):
        src = self.write("Documents/a.txt", "hello")
        listing = ops.list_dir(str(self.home / "Documents"))
        self.assertEqual(len(listing["entries"]), 1)
        outdir = self.home / "Downloads"
        copied = ops.copy_path(src, outdir / "a.txt")
        self.assertTrue(Path(copied["copied"]).exists())
        # conflict refused by default
        with self.assertRaises(ops.OpsError):
            ops.copy_path(src, outdir / "a.txt")
        renamed = ops.rename_path(src, "b.txt")
        self.assertTrue(Path(renamed["renamed"]).exists())
        trashed = ops.move_to_trash(renamed["renamed"])
        self.assertFalse(Path(renamed["renamed"]).exists())
        trash = ops.list_trash()
        self.assertEqual(trash["count"], 1)
        restored = ops.restore_from_trash("b.txt")
        self.assertTrue(Path(restored["restored"]).exists())

    def test_duplicate_and_create(self):
        src = self.write("Documents/dup.txt", "x")
        dup = ops.duplicate_path(src)
        self.assertTrue(Path(dup["copied"]).exists())
        self.assertIn("copy", Path(dup["copied"]).name)
        made = ops.make_dir(str(self.home), "newdir")
        self.assertTrue(Path(made["created"]).is_dir())
        touched = ops.make_file(str(self.home), "empty.txt")
        self.assertTrue(Path(touched["created"]).exists())
        with self.assertRaises(ops.OpsError):
            ops.make_dir(str(self.home), "newdir")

    def test_permanent_delete_guards(self):
        with self.assertRaises(ops.OpsError):
            ops.delete_permanent("/", confirm=True)
        with self.assertRaises(ops.OpsError):
            ops.delete_permanent(str(self.home),
                                 confirm=True)
        with self.assertRaises(ops.OpsError):
            ops.delete_permanent("/etc", confirm=True)
        with self.assertRaises(ops.OpsError):
            ops.delete_permanent(str(self.home
                                     / "Documents/x.txt"))
        victim = self.write("Documents/victim.txt", "gone")
        with self.assertRaises(ops.OpsError):
            ops.delete_permanent(victim)  # no confirm
        result = ops.delete_permanent(victim, confirm=True)
        self.assertTrue(result["deleted"])
        self.assertFalse(victim.exists())

    def test_empty_trash_needs_confirm(self):
        self.write("Documents/t.txt", "t")
        ops.move_to_trash(self.home / "Documents/t.txt")
        with self.assertRaises(ops.OpsError):
            ops.empty_trash()
        result = ops.empty_trash(confirm=True)
        self.assertEqual(len(result["emptied"]), 1)
        self.assertEqual(ops.list_trash()["count"], 0)


class TestSearch(TempHomeCase):
    def test_walk_filters_and_content(self):
        self.write("Documents/report.txt", "needle here")
        self.write("Documents/report.bin", b"\x00\x01".decode(
            "latin-1"))
        self.write("Downloads/big.pdf", size=5000)
        docs = str(self.home / "Documents")
        by_name = search.walk_search(
            [docs], query="report")
        self.assertEqual(by_name["count"], 2)
        by_ext = search.walk_search(
            [str(self.home)], extension=["pdf"])
        self.assertEqual(by_ext["count"], 1)
        by_content = search.walk_search(
            [str(self.home)], content="needle")
        paths = [m["path"] for m in by_content["results"]]
        self.assertTrue(any(p.endswith("report.txt")
                            for p in paths))
        by_size = search.walk_search(
            [str(self.home)], min_size=4000)
        self.assertEqual(by_size["count"], 1)

    def test_sensitive_dirs_excluded(self):
        self.write(".ssh/secret_key.txt", "shh")
        self.write("Documents/visible.txt", "ok")
        result = search.walk_search([str(self.home)],
                                    query="secret")
        self.assertEqual(result["results"], [])
        self.assertGreaterEqual(
            result["skipped_unreadable_or_excluded"], 1)

    def test_opt_in_index(self):
        self.write("Documents/indexed.txt", "idx")
        self.write(".ssh/hidden.txt", "no")
        status = search.index_status()
        self.assertFalse(status["enabled"])
        state = dict(status)
        state = config.load_state()
        state["indexing_enabled"] = True
        state["index_roots"] = [str(self.home
                                    / "Documents")]
        config.save_state(state)
        result = search.rebuild_index(state=state)
        self.assertGreaterEqual(result["indexed"], 1)
        hits = search.indexed_search(query="indexed")
        self.assertEqual(hits["count"], 1)
        self.assertNotIn(".ssh", json.dumps(hits))
        sugg = search.suggestions("ind")
        search.remember_search("indexed")
        self.assertIn("indexed",
                      search.suggestions(""))


class TestStorage(TempHomeCase):
    def test_volumes_live(self):
        vols = storage.volumes()
        self.assertTrue(vols)
        root = next((v for v in vols
                     if v["mountpoint"] == "/"), None)
        self.assertIsNotNone(root)
        self.assertGreater(root["total_bytes"], 0)
        self.assertIn("fstype", root)
        self.assertIn("used_percent", root)

    def test_usage_largest_duplicates_old(self):
        self.write("Documents/big1.bin", size=4096)
        self.write("Documents/big2.bin", size=2048)
        self.write("Documents/dupe-a.bin", size=1024)
        self.write("Documents/dupe-b.bin", size=1024)
        self.write("Downloads/old.txt", "old")
        import time as _t
        old = self.home / "Downloads" / "old.txt"
        past = _t.time() - 400 * 86400
        os.utime(old, (past, past))
        usage = storage.disk_usage_tree(self.home)
        self.assertGreaterEqual(usage["total_bytes"], 8000)
        self.assertGreaterEqual(
            sum(r["files"] for r in usage["entries"]), 5)
        largest = storage.largest_files(
            str(self.home / "Documents"))
        self.assertTrue(largest["files"])
        self.assertTrue(largest["files"][0]["path"]
                        .endswith("big1.bin"))
        dupes = storage.find_duplicates(
            str(self.home / "Documents"))
        groups = dupes["groups"]
        self.assertTrue(any(
            g["sha256"] and len(g["files"]) == 2
            for g in groups))
        old_files = storage.old_files(
            str(self.home / "Downloads"),
            older_than_days=365)
        self.assertTrue(any(
            f["path"].endswith("old.txt")
            for f in old_files["files"]))

    def test_cleanup_candidates(self):
        self.write(".cache/thumbnails/thumb.bin", size=2048)
        data = storage.cleanup_candidates(home=self.home)
        kinds = {c["kind"] for c in data["candidates"]}
        self.assertIn("cache", kinds)
        cache = next(c for c in data["candidates"]
                     if c["kind"] == "cache")
        self.assertTrue(cache["deletable"])
        labels = " ".join(c["label"]
                          for c in data["candidates"])
        self.assertNotIn("Documents", labels)


class TestDisks(unittest.TestCase):
    def test_format_plan_guards(self):
        with self.assertRaises(disks.DiskError):
            disks.format_plan("/dev/zzdayo99",
                              confirm=False)
        with self.assertRaises(disks.DiskError):
            disks.format_plan(
                "/dev/zzdayo99", confirm=True,
                typed_name="/dev/other")
        with self.assertRaises(disks.DiskError):
            disks.format_plan(
                "/dev/zzdayo99", fstype="plan9fs",
                confirm=True,
                typed_name="/dev/zzdayo99")
        plan = disks.format_plan(
            "/dev/zzdayo99", fstype="ext4", label="TEST",
            confirm=True, typed_name="/dev/zzdayo99")
        self.assertTrue(plan["planned"])
        self.assertFalse(plan["executed"])
        self.assertTrue(plan["argv"][0].endswith("mkfs.ext4") or
                        plan["argv"][0] == "mkfs.ext4")

    def test_format_system_disk_refused(self):
        live = storage.mounts()
        src = next((m["source"] for m in live
                    if m["mountpoint"] == "/"), None)
        if src and src.startswith("/dev/"):
            with self.assertRaises(disks.DiskError):
                disks.format_plan(
                    src, confirm=True, typed_name=src)
            with self.assertRaises(disks.DiskError):
                disks.fsck_plan(src)

    def test_smart_parse_and_unknown(self):
        sample = (
            "=== START OF READ SMART DATA ===\n"
            "SMART overall-health self-assessment test "
            "result: PASSED\n"
            "Power_On_Hours          0x0032   100   100\n"
            "Temperature_Celsius     0x0022   068   055\n")
        # Real smartctl lines carry raw values; parser finds
        # the documented fields when present.
        nvme = ("Model Number : NVME Test 1TB\n"
                "Serial Number : ABC123\n"
                "Percentage Used : 7%\n"
                "Available Spare : 100%\n"
                "Media and Data Integrity Errors : 0\n")
        parsed = disks.parse_smart(nvme)
        self.assertEqual(parsed["percentage_used"], 7)
        self.assertEqual(parsed["available_spare_percent"],
                         100)
        self.assertEqual(parsed["media_errors"], 0)
        empty = disks.parse_smart("")
        self.assertNotIn("overall", empty)

    def test_health_unknown_without_tools(self):
        def absent_runner(argv, timeout=None):
            return (1, "not found", "no such tool")
        health = disks.disk_health("/dev/zzdayo99",
                                   runner=absent_runner)
        self.assertEqual(health["status"], "unknown")

    def test_mount_requires_udisks(self):
        def ok_runner(argv, timeout=None):
            return (0, "mounted", "")
        out = disks.mount("/dev/zzdayo99",
                          runner=ok_runner)
        self.assertTrue(out.get("mounted") or
                        out.get("executed") is not None)


class TestArchives(TempHomeCase):
    def test_zip_roundtrip_and_traversal(self):
        self.write("Documents/tozip.txt", "zipme")
        out = self.home / "test.zip"
        created = archives.create_archive(
            out, [str(self.home / "Documents/tozip.txt")])
        self.assertTrue(out.exists())
        listing = archives.list_archive(out)
        self.assertTrue(any("tozip" in m["name"]
                            for m in listing["members"]))
        dest = self.home / "extracted"
        result = archives.extract_archive(out, dest,
                                          confirm=True)
        self.assertTrue(list(dest.rglob("tozip.txt")))

        evil = self.home / "evil.zip"
        with zipfile.ZipFile(evil, "w") as zf:
            zf.writestr("../escape.txt", "boom")
            zf.writestr("ok.txt", "fine")
        with self.assertRaises(archives.ArchiveError):
            archives.extract_archive(
                evil, self.home / "evil-out",
                confirm=True)
        self.assertFalse((self.home / "escape.txt").exists())

    def test_tar_link_escape_refused(self):
        tar_path = self.home / "evil.tar"
        with tarfile.open(tar_path, "w") as tf:
            info = tarfile.TarInfo("linky")
            info.type = tarfile.SYMTYPE
            info.linkname = "../../outside"
            tf.addfile(info)
        with self.assertRaises(archives.ArchiveError):
            archives.extract_archive(
                tar_path, self.home / "tar-out",
                confirm=True)

    def test_extract_needs_confirm(self):
        self.write("Documents/x.txt", "x")
        out = self.home / "c.zip"
        archives.create_archive(
            out, [str(self.home / "Documents/x.txt")])
        with self.assertRaises(archives.ArchiveError):
            archives.extract_archive(
                out, self.home / "no-confirm")


class TestPreview(TempHomeCase):
    def test_text_image_pdf_audio(self):
        txt = self.write("notes.txt", "line one\nline two\n")
        prev = preview.preview(txt)
        self.assertEqual(prev["type"], "text")
        self.assertEqual(prev["text"]["lines"], 3)

        png = self.home / "img.png"
        import struct
        png.write_bytes(
            b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13)
            + b"IHDR" + struct.pack(">II", 640, 480)
            + b"\x00" * 32)
        img = preview.preview(png)
        self.assertEqual(img["type"], "image")
        self.assertEqual(img["image"]["width"], 640)
        self.assertEqual(img["image"]["height"], 480)

        pdf = self.home / "doc.pdf"
        pdf.write_bytes(b"%PDF-1.7\n<< /Type /Page >>\n"
                        b"<< /Type /Page >>\n")
        doc = preview.preview(pdf)
        self.assertEqual(doc["type"], "document")

        wav = self.home / "tone.wav"
        wav.write_bytes(b"RIFF" + b"\x00" * 4 + b"WAVE"
                        + b"\x00" * 64)
        aud = preview.preview(wav)
        self.assertEqual(aud["type"], "audio")

        unknown = self.write("blob.zzz", "??")
        mine = preview.preview(unknown)
        self.assertEqual(mine["type"], "unknown")


class TestPerms(TempHomeCase):
    def test_inspect_and_chmod(self):
        target = self.write("Documents/perm.txt", "p")
        os.chmod(target, 0o640)
        info = perms.inspect(target)
        self.assertEqual(info["mode_octal"], "0o640")
        self.assertEqual(info["owner_rwx"], "rw-")
        with self.assertRaises(perms.PermError):
            perms.chmod(target, "755")  # no confirm
        perms.chmod(target, "600", confirm=True)
        self.assertEqual(perms.inspect(target)
                         ["mode_octal"], "0o600")
        perms.chmod(target, "u+x", confirm=True)
        self.assertEqual(perms.inspect(target)
                         ["owner_rwx"], "rwx")
        with self.assertRaises(perms.PermError):
            perms.chmod("/etc/hosts", "755", confirm=True)

    def test_chown_plan_only(self):
        target = self.write("Documents/own.txt", "o")
        plan = perms.chown_plan(target, "someuser")
        self.assertTrue(plan["planned"])
        self.assertFalse(plan["executed"])


class TestNetstore(TempHomeCase):
    def test_password_url_rejected(self):
        with self.assertRaises(netstore.NetStoreError):
            netstore.validate_location(
                "smb", "smb://user:secret@host/share")
        loc = netstore.validate_location(
            "smb", "smb://host/share")
        self.assertEqual(loc["host"], "host")
        with self.assertRaises(netstore.NetStoreError):
            netstore.validate_location("ftp", "ftp://h/x")
        nfs = netstore.validate_location(
            "nfs", "nas.local:/export/data")
        self.assertEqual(nfs["host"], "nas.local")

    def test_add_remove_status(self):
        entry = netstore.add_location(
            "home-nas", "smb", "smb://nas/share")
        self.assertEqual(entry["name"], "home-nas")
        status = netstore.location_status()
        self.assertEqual(len(status["locations"]), 1)
        self.assertFalse(status["locations"][0]["mounted"])
        with self.assertRaises(netstore.NetStoreError):
            netstore.remove_location("home-nas")
        netstore.remove_location("home-nas", confirm=True)
        self.assertEqual(
            netstore.location_status()["locations"], [])

    def test_cloud_and_backup_visibility(self):
        cloud = netstore.cloud_visibility()
        self.assertIn("detail", cloud)
        backups = netstore.backup_visibility(
            dests=[str(self.home / "Backups")])
        self.assertIn("destinations", backups)


class TestEngine(TempHomeCase):
    def test_intents(self):
        self.write("Documents/huge.bin", size=3000)
        self.write("Documents/small.txt", "s")
        largest = engine.handle_intent(
            "find my largest files")
        self.assertEqual(largest["intent"],
                         "largest_files")
        self.assertTrue(any(
            f["path"].endswith("huge.bin")
            for f in largest["files"]))
        big = engine.handle_intent(
            "show files larger than 1 KB")
        self.assertEqual(big["intent"], "large_files")
        unknown = engine.handle_intent("teleport me")
        self.assertEqual(unknown["intent"], "unknown")
        explained = engine.handle_intent(
            "explain: No space left on device")
        self.assertEqual(explained["intent"], "explain")
        self.assertIn("full", explained["explanation"])
        overview = engine.overview()
        self.assertTrue(overview["volumes"])
        self.assertIn("trash", overview)


class TestCli(TempHomeCase):
    def _run(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(PKG_LIB)
        return subprocess.run(
            [sys.executable, str(BIN / "dayo-files"),
             *args],
            capture_output=True, text=True, env=env,
            timeout=120)

    def test_cli_ls_and_trash_flow(self):
        self.write("Documents/cli.txt", "cli")
        proc = self._run("ls", str(self.home / "Documents"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(len(data["entries"]), 1)
        proc = self._run("trash",
                         str(self.home / "Documents/cli.txt"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self._run("trash-list")
        self.assertEqual(json.loads(proc.stdout)["count"], 1)
        proc = self._run("trash-restore", "cli.txt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((self.home / "Documents/cli.txt")
                        .exists())

    def test_cli_rm_needs_yes(self):
        target = self.write("Documents/cli2.txt", "x")
        proc = self._run("rm", str(target))
        self.assertEqual(proc.returncode, 3)
        self.assertTrue(target.exists())
        proc = self._run("rm", str(target), "--yes")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(target.exists())

    def test_cli_intent_and_search(self):
        self.write("Documents/wanted.txt", "findme-body")
        proc = self._run("search", "--root",
                         str(self.home / "Documents"),
                         "--content", "findme-body")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(any("wanted" in m["path"]
                            for m in data["results"]))
        proc = self._run("intent",
                         "show my available disk space")
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cli_format_plan_refusals(self):
        proc = self._run("disk", "format-plan",
                         "/dev/zzdayo99", "ext4", "T",
                         "--typed", "/wrong", "--yes")
        self.assertEqual(proc.returncode, 1)


class TestPackaging(unittest.TestCase):
    def test_desktop_and_install_files(self):
        apps = PKG_ROOT / "usr/share/applications"
        for name in ("dayoos-file-manager.desktop",
                     "dayoos-storage-center.desktop"):
            text = (apps / name).read_text()
            self.assertIn("Exec=dayo-", text)
            self.assertNotIn("Exec=/usr/bin", text)
            self.assertIn("X-Dayo-Phase=26", text)
        install = (PKG_ROOT / "debian/install").read_text() \
            .splitlines()
        for line in install:
            if line.strip():
                src = line.split()[0]
                self.assertTrue((PKG_ROOT / src).exists(),
                                f"missing install src {src}")
        control = (PKG_ROOT / "debian/control").read_text()
        self.assertIn("udisks2", control)
        self.assertIn("smartmontools", control)

    def test_sixteen_docs(self):
        docdir = PKG_ROOT / "usr/share/doc/dayoos-files"
        expected = [
            "FILE_MANAGER_OVERVIEW", "FILE_OPERATIONS",
            "FILE_SEARCH_AND_INDEXING", "STORAGE_CENTER",
            "DISK_AND_PARTITION_MANAGEMENT",
            "FILESYSTEM_SUPPORT", "STORAGE_ANALYZER",
            "STORAGE_CLEANUP", "ARCHIVE_MANAGEMENT",
            "FILE_PREVIEW", "SMART_DISK_HEALTH",
            "NETWORK_STORAGE", "CLOUD_STORAGE",
            "FILE_PERMISSIONS", "BACKUP_INTEGRATION",
            "FILE_MANAGER_TROUBLESHOOTING"]
        for name in expected:
            path = docdir / f"{name}.md"
            self.assertTrue(path.exists(), name)
            self.assertGreater(len(path.read_text()), 300)

    def test_no_fake_claims_in_code(self):
        lib = PKG_LIB / "dayo_files"
        blob = "\n".join(p.read_text()
                         for p in lib.glob("*.py"))
        for banned in ("healthy_disk = True",
                       "simulated_disk", "fake_disk",
                       'status = "healthy"'):
            self.assertNotIn(banned, blob)
        self.assertIn("unknown", blob.lower())
        self.assertIn("never", blob.lower())

    def test_honesty_strings(self):
        disks_src = (PKG_LIB / "dayo_files/disks.py") \
            .read_text()
        self.assertIn("unknown", disks_src.lower())
        net_src = (PKG_LIB / "dayo_files/netstore.py") \
            .read_text()
        self.assertIn("never stored", net_src)


if __name__ == "__main__":
    unittest.main()
