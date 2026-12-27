"""Tests for Phase 12 release tooling.

The ISO parser is verified against synthetic ISO9660 images built
byte-by-byte here (the sandbox has no xorriso/QEMU and cannot build a
real ISO). These tests prove the *parser*, not a real Dayo ISO.
"""

import hashlib
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "verify_iso", str(ROOT / "tools" / "verify-iso.py"))
verify_iso = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify_iso)

SECTOR = 2048


def dir_record(name, extent, size, is_dir):
    raw_name = name.encode("ascii")
    rec = bytearray(33 + len(raw_name))
    if len(rec) % 2:
        rec.append(0)
    rec[0] = len(rec)
    struct.pack_into("<I", rec, 2, extent)
    struct.pack_into("<I", rec, 10, size)
    rec[18:25] = bytes([124, 1, 1, 0, 0, 0, 0])
    rec[25] = 0x02 if is_dir else 0x00
    struct.pack_into("<H", rec, 28, 1)
    rec[32] = len(raw_name)
    rec[33:33 + len(raw_name)] = raw_name
    return bytes(rec)


def blk(blob):
    return bytes(blob).ljust(SECTOR, b"\x00")


def build_iso(path, label="DAYOOS", with_efi=True, squashfs_size=123456):
    """Minimal ISO9660: PVD @16, terminator @17, dirs from sector 20."""
    sectors = {}
    # extents: root=20, liveos=21, live=22, boot=23, grub=24, efi=25, efiboot=26, disk=27
    def dir_bytes(entries):
        blob = b"".join(dir_record(n, e, s, d) for n, e, s, d in entries)
        return blob.ljust(SECTOR, b"\x00")

    sectors[27] = dir_bytes([("INFO.;1", 30, 32, False)])
    sectors[30] = b"DAYO OS live\n".ljust(SECTOR, b"\x00")
    # Rock Ridge: long name FILESYSTEM.SQUASHFS is stored
    # mangled in the raw 8.3 field + full name in an NM entry.
    nm = b"NM" + bytes([5 + len(b"filesystem.squashfs"), 1, 0]) \
        + b"filesystem.squashfs"
    sq_rec = bytearray(dir_record("FILESY~1.SQ;1", 40,
                                  squashfs_size, False))
    if len(sq_rec) % 2:
        sq_rec.append(0)
    sq_blob = bytearray(bytes(sq_rec) + nm)
    sq_blob[0] = len(sq_blob)  # record length includes SU area
    sq_blob = bytes(sq_blob)
    sectors[22] = blk(sq_blob + dir_record(
        "VMLINUZ.;1", 41, 5000, False) + dir_record(
        "INITRD.IMG;1", 42, 6000, False))
    sectors[24] = dir_bytes([("GRUB.CFG;1", 43, 900, False)])
    sectors[23] = dir_bytes([("GRUB", 24, SECTOR, True)])
    sectors[26] = dir_bytes([("BOOTX64.EFI;1", 44, 7000, False)])
    sectors[25] = dir_bytes([("BOOT", 26, SECTOR, True)])
    root_entries = [("LIVE", 22, SECTOR, True),
                    ("BOOT", 23, SECTOR, True), (".DISK", 27, SECTOR, True)]
    if with_efi:
        root_entries.append(("EFI", 25, SECTOR, True))
    sectors[20] = dir_bytes(root_entries)

    image = bytearray(64 * SECTOR)
    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[40:72] = label.encode("ascii").ljust(32, b" ")
    struct.pack_into("<H", pvd, 128, SECTOR)
    struct.pack_into(">H", pvd, 130, SECTOR)
    root_rec = dir_record("", 20, SECTOR, True)
    # root record name field is a single 0x00 byte in real ISOs
    root_rec = bytearray(root_rec[:34])
    pvd[156:156 + 34] = root_rec
    image[16 * SECTOR:17 * SECTOR] = pvd
    term = bytearray(SECTOR)
    term[0] = 255
    term[1:6] = b"CD001"
    image[17 * SECTOR:18 * SECTOR] = term
    for sector_no, blob in sectors.items():
        image[sector_no * SECTOR:(sector_no + 1) * SECTOR] = blob[:SECTOR]
    # file payloads (sizes honored by parser; content for extract test)
    image[40 * SECTOR:40 * SECTOR + 16] = b"SQUASHFS-PAYLOAD"
    Path(path).write_bytes(bytes(image))
    return path


class IsoParserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-iso-test-"))
        self.iso = build_iso(self.tmp / "dayoos-1.0.0-amd64.iso")

    def test_inventory_and_verify(self):
        report = verify_iso.verify(str(self.iso), expected_label="DAYOOS")
        self.assertTrue(report["valid"],
                        [c for c in report["checks"] if c["status"] == "fail"])
        files = report["files"]
        self.assertEqual(files["live/filesystem.squashfs"], 123456)
        self.assertIn("live/vmlinuz", files)
        self.assertIn("boot/grub/grub.cfg", files)
        self.assertEqual(files["efi/boot/bootx64.efi"], 7000)
        self.assertIn(".disk/info", files)
        self.assertEqual(report["volume_label"], "DAYOOS")

    def test_wrong_label_fails(self):
        report = verify_iso.verify(str(self.iso), expected_label="OTHER")
        self.assertFalse(report["valid"])

    def test_missing_efi_warns_not_fails(self):
        iso2 = build_iso(self.tmp / "bios-only.iso", with_efi=False)
        report = verify_iso.verify(str(iso2))
        efi_check = next(c for c in report["checks"] if c["id"] == "efi")
        self.assertEqual(efi_check["status"], "warn")
        self.assertTrue(report["valid"])

    def test_sha256sums_verification(self):
        digest = hashlib.sha256(self.iso.read_bytes()).hexdigest()
        sums = self.tmp / "SHA256SUMS"
        sums.write_text(f"{digest}  {self.iso.name}\n")
        report = verify_iso.verify(str(self.iso), sums_path=str(sums))
        check = next(c for c in report["checks"] if c["id"] == "sha256sums")
        self.assertEqual(check["status"], "pass")
        sums.write_text(f"{'0' * 64}  {self.iso.name}\n")
        report2 = verify_iso.verify(str(self.iso), sums_path=str(sums))
        self.assertFalse(report2["valid"])

    def test_garbage_file_rejected(self):
        bad = self.tmp / "bad.iso"
        bad.write_bytes(b"not an iso" * 100)
        report = verify_iso.verify(str(bad))
        self.assertFalse(report["valid"])

    def test_extract(self):
        dest = self.tmp / "squashfs.img"
        rc = verify_iso.main(["--extract", "live/filesystem.squashfs",
                              str(dest), str(self.iso)])
        self.assertEqual(rc, 0)
        self.assertTrue(dest.read_bytes().startswith(b"SQUASHFS-PAYLOAD"))


class BuildConfigScriptTests(unittest.TestCase):
    def test_build_conf_and_scripts(self):
        conf = (ROOT / "build" / "build.conf").read_text()
        self.assertIn("DAYOOS_VOLID", conf)
        self.assertIn("DAYOOS_CHANNEL", conf)
        for script in ("tools/check-build-prereqs.sh", "tools/boot-test.sh",
                       "build-iso.sh", "build/build.sh",
                       "build/hooks/96-boot-branding.sh"):
            path = ROOT / script
            self.assertTrue(path.is_file(), script)
            result = subprocess.run(["bash", "-n", str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f"{script}: {result.stderr}")

    def test_boot_test_dry_run_and_skip(self):
        dry = subprocess.run(
            ["bash", str(ROOT / "tools/boot-test.sh"), "--iso", "x.iso",
             "--dry-run"], capture_output=True, text=True)
        self.assertEqual(dry.returncode, 0)
        self.assertIn("[dry-run]", dry.stdout)
        real = subprocess.run(
            ["bash", str(ROOT / "tools/boot-test.sh"), "--iso", "x.iso"],
            capture_output=True, text=True)
        if shutil_qemu_missing():
            self.assertEqual(real.returncode, 77)
            self.assertIn("SKIP", real.stdout)

    def test_workflow_release_requires_manual_approval(self):
        workflow = (ROOT / ".github/workflows/build-iso.yml").read_text()
        self.assertIn("verify-iso.py", workflow)
        self.assertIn("boot-test", workflow)
        # Publishing must not happen automatically on tag push.
        self.assertIn("workflow_dispatch", workflow)
        self.assertNotIn("startsWith(github.ref, 'refs/tags/v')", workflow)


def shutil_qemu_missing():
    import shutil
    return shutil.which("qemu-system-x86_64") is None


if __name__ == "__main__":
    unittest.main(verbosity=2)
