"""Tests for the Dayo Installer support engine.

Calamares itself is not executed against real disks anywhere here:
disk inventory comes from a stub ``lsblk`` and synthetic proc/sysfs
trees, planning is pure deterministic math, and ``launch_installer``
is exercised only against stub ``calamares``/``pkexec`` binaries that
record their argv. No real partitioning happens in tests.
"""

import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "usr" / "lib" / "python3" / "dist-packages"))

from dayo_installer import engine as inst  # noqa: E402

MIB = 1024 * 1024
GIB = 1024 * MIB
_REAL_CALAMARES = shutil.which("calamares")


def stub(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/usr/bin/env python3\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


def lsblk_stub_body(efi_mount):
    payload = {
        "blockdevices": [
            {"name": "sda", "size": 500 * GIB, "type": "disk",
             "model": "Samsung SSD 970", "vendor": None, "serial": "S4DT",
             "tran": "nvme", "rm": False, "mountpoints": [None],
             "children": [
                 {"name": "sda1", "size": 512 * MIB, "type": "part",
                  "fstype": "vfat",
                  "parttype": "C12A7328-F81F-11D2-BA4B-00A0C93EC93B",
                  "parttypename": "EFI System",
                  "mountpoints": [str(efi_mount)], "label": "SYSTEM"},
                 {"name": "sda2", "size": 200 * GIB, "type": "part",
                  "fstype": "ntfs", "parttype": inst.MS_BASIC_GUID,
                  "parttypename": "Microsoft basic data",
                  "mountpoints": ["C:\\"], "label": None},
                 {"name": "sda3", "size": 100 * GIB, "type": "part",
                  "fstype": "ext4", "parttype": None,
                  "parttypename": "Linux filesystem",
                  "mountpoints": [None], "label": None},
             ]},
            {"name": "sdb", "size": 16 * GIB, "type": "disk",
             "model": "USB Flash Disk", "vendor": None, "serial": "USB001",
             "tran": "usb", "rm": True, "mountpoints": [None],
             "children": [
                 {"name": "sdb1", "size": 16 * GIB, "type": "part",
                  "fstype": "iso9660", "parttype": None,
                  "parttypename": None,
                  "mountpoints": ["/run/live/medium"], "label": "DAYO"},
             ]},
        ]
    }
    return "import sys\nprint(%r)\n" % json.dumps(payload)


class InstallerTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-installer-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.sysfs = self.tmp / "sys"
        self.proc = self.tmp / "proc"
        self.stub_dir = self.tmp / "bin"
        self.efi_mount = self.tmp / "efimnt"
        (self.efi_mount / "EFI" / "Microsoft" / "Boot").mkdir(parents=True)
        (self.efi_mount / "EFI" / "Microsoft" / "Boot" / "bootmgfw.efi").write_text("x")
        for d in (self.sysfs, self.proc, self.stub_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._old = {k: os.environ.get(k) for k in
                     ("PATH", "DAYO_SYSFS", "DAYO_PROC", "DAYO_FIRMWARE")}
        os.environ.update({"DAYO_SYSFS": str(self.sysfs),
                           "DAYO_PROC": str(self.proc),
                           "DAYO_FIRMWARE": "uefi"})
        self.addCleanup(self._restore)
        # Fake proc: live medium on sdb, RAM 16 GiB
        self._w(self.proc / "mounts",
                "/dev/sdb1 /run/live/medium iso9660 ro,noauto 0 0\n"
                "/dev/sda1 /boot/efi vfat rw 0 0\nproc /proc proc rw 0 0\n")
        self._w(self.proc / "meminfo", "MemTotal:       16384000 kB\n")
        stub(self.stub_dir, "lsblk", lsblk_stub_body(self.efi_mount))
        os.environ["PATH"] = f"{self.stub_dir}:{self._old.get('PATH', '')}"

    def _restore(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _w(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


class InventoryTests(InstallerTestCase):
    def test_disk_inventory_and_live_exclusion(self):
        disks = {d["name"]: d for d in inst.disk_inventory()}
        self.assertEqual(disks["sda"]["size_bytes"], 500 * GIB)
        self.assertEqual(len(disks["sda"]["partitions"]), 3)
        esp = disks["sda"]["partitions"][0]
        self.assertTrue(esp["is_esp"])
        self.assertTrue(disks["sdb"]["is_live_media"])
        self.assertFalse(disks["sda"]["is_live_media"])
        hints = " ".join(disks["sda"]["existing_os_hints"])
        self.assertIn("Windows_BOOT", hints)
        self.assertIn("EFI System Partition", hints)

    def test_disk_of(self):
        self.assertEqual(inst._disk_of("sda1"), "sda")
        self.assertEqual(inst._disk_of("nvme0n1p2"), "nvme0n1")
        self.assertEqual(inst._disk_of("mmcblk0p1"), "mmcblk0")
        self.assertEqual(inst._disk_of("sda"), "sda")

    def test_preflight(self):
        result = inst.preflight()
        self.assertEqual(result["firmware"], "uefi")
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertEqual(by_id["firmware"]["status"], "pass")
        self.assertIn("excluded", by_id["live-media"]["detail"])
        self.assertEqual(by_id["disks"]["status"], "pass")
        self.assertEqual(by_id["calamares"]["status"], "warn")  # stub absent
        self.assertTrue(result["ok"])


class PlanTests(InstallerTestCase):
    def setUp(self):
        super().setUp()
        self.sda = inst.find_disk("sda")
        self.sdb = inst.find_disk("sdb")

    def test_plan_auto_uefi_reuses_esp(self):
        plan = inst.plan_auto(self.sda, firmware="uefi", filesystem="ext4",
                              swap_mode="file")
        roles = {p["role"]: p for p in plan["partitions"]}
        self.assertEqual(roles["efi"]["action"], "reuse")
        self.assertEqual(roles["root"]["mountpoint"], "/")
        self.assertEqual(roles["root"]["filesystem"], "ext4")
        self.assertNotIn("swap", roles)  # swap file mode
        result = inst.validate_plan(plan, self.sda)
        self.assertTrue(result["valid"], result["errors"])

    def test_plan_auto_bios_and_swap_partition_home(self):
        plan = inst.plan_auto(self.sdb.__class__({
            "name": "sdz", "device": "/dev/sdz", "size_bytes": 120 * GIB,
            "is_live_media": False, "partitions": [],
            "existing_os_hints": []}), firmware="bios", filesystem="btrfs",
            swap_mode="partition", separate_home=True, ram_bytes=16 * GIB)
        roles = {p["role"]: p for p in plan["partitions"]}
        self.assertEqual(roles["biosboot"]["size_bytes"], MIB)
        self.assertEqual(roles["swap"]["size_bytes"], 8 * GIB)  # capped
        self.assertEqual(roles["home"]["mountpoint"], "/home")
        created = sum(p["size_bytes"] for p in plan["partitions"]
                      if p["action"] == "create")
        self.assertLessEqual(created, 120 * GIB)
        result = inst.validate_plan(plan, None)
        self.assertTrue(result["valid"], result["errors"])

    def test_plan_guards(self):
        with self.assertRaises(inst.InstallerError):
            inst.plan_auto(self.sdb, firmware="uefi")  # live media
        with self.assertRaises(inst.InstallerError):
            inst.plan_auto(self.sda, firmware="uefi", filesystem="xfs")
        with self.assertRaises(inst.InstallerError):
            inst.plan_alongside(self.sda, None, firmware="uefi")
        with self.assertRaises(inst.InstallerError):
            inst.plan_alongside(self.sda, 4 * GIB, firmware="uefi")

    def test_plan_alongside_ok(self):
        plan = inst.plan_alongside(self.sda, 60 * GIB, firmware="uefi",
                                   filesystem="ext4", swap_mode="file")
        roles = {p["role"]: p for p in plan["partitions"]}
        self.assertEqual(roles["efi"]["action"], "reuse")
        self.assertGreaterEqual(roles["root"]["size_bytes"], 8 * GIB)
        result = inst.validate_plan(plan, self.sda)
        self.assertTrue(result["valid"], result["errors"])

    def test_validate_catches_errors(self):
        plan = inst.plan_auto(self.sda, firmware="uefi")
        plan["partitions"].append(dict(plan["partitions"][0]))  # dup mount
        result = inst.validate_plan(plan, self.sda)
        self.assertFalse(result["valid"])
        self.assertTrue(any("Duplicate" in e for e in result["errors"]))

        plan2 = inst.plan_auto(self.sda, firmware="uefi")
        for part in plan2["partitions"]:
            if part["role"] == "root":
                part["filesystem"] = "xfs"
                part["size_bytes"] = GIB
        result2 = inst.validate_plan(plan2, self.sda)
        self.assertFalse(result2["valid"])
        self.assertTrue(any("Root filesystem" in e for e in result2["errors"]))

        plan3 = inst.plan_auto(self.sda, firmware="uefi")
        plan3["partitions"] = [p for p in plan3["partitions"]
                               if p["role"] != "efi"]
        result3 = inst.validate_plan(plan3, self.sda)
        self.assertFalse(result3["valid"])
        self.assertTrue(any("no EFI" in e for e in result3["errors"]))


class VerifyTargetTests(InstallerTestCase):
    def _make_target(self, liveuser=False):
        root = self.tmp / "target"
        (root / "boot/grub").mkdir(parents=True)
        (root / "boot/efi/EFI/debian").mkdir(parents=True)
        (root / "boot/efi/EFI/debian/grubx64.efi").write_text("x")
        (root / "boot/vmlinuz-6.12.0").write_text("x")
        (root / "boot/initrd.img-6.12.0").write_text("x")
        (root / "boot/grub/grub.cfg").write_text("# grub\n")
        (root / "etc").mkdir(parents=True, exist_ok=True)
        (root / "etc/fstab").write_text(
            "UUID=abc / ext4 defaults 0 1\nUUID=def /boot/efi vfat umask=0077 0 1\n")
        passwd = "root:x:0:0:root:/root:/bin/bash\n"
        passwd += "dayo:x:1000:1000:Dayo:/home/dayo:/bin/bash\n"
        if liveuser:
            passwd += "liveuser:x:1001:1001::/home/liveuser:/bin/bash\n"
        (root / "etc/passwd").write_text(passwd)
        (root / "etc/os-release").write_text('NAME="Dayo OS"\n')
        return root

    def test_verify_ok(self):
        result = inst.verify_target(str(self._make_target()))
        self.assertTrue(result["valid"],
                        [c for c in result["checks"] if c["status"] == "fail"])
        statuses = {c["id"]: c["status"] for c in result["checks"]}
        self.assertEqual(statuses["liveuser-absent"], "pass")

    def test_verify_catches_liveuser_and_missing_grub(self):
        root = self._make_target(liveuser=True)
        (root / "boot/grub/grub.cfg").unlink()
        result = inst.verify_target(str(root))
        self.assertFalse(result["valid"])
        statuses = {c["id"]: c["status"] for c in result["checks"]}
        self.assertEqual(statuses["liveuser-absent"], "fail")
        self.assertEqual(statuses["grub"], "fail")


class LaunchRecoveryTests(InstallerTestCase):
    def test_launch_requires_confirmation(self):
        with self.assertRaises(inst.ConfirmationRequired):
            inst.launch_installer(confirm=False)

    def test_launch_invokes_pkexec_calamares(self):
        log = self.tmp / "argv.log"
        stub(self.stub_dir, "calamares",
             f"open({str(log)!r}, 'a').write('calamares:' + ' '.join(__import__('sys').argv[1:]) + '\\n')\n")
        stub(self.stub_dir, "pkexec",
             "import subprocess, sys\n"
             "sys.exit(subprocess.run(sys.argv[1:]).returncode)\n")
        out = inst.launch_installer(confirm=True)
        self.assertEqual(out["returncode"], 0)
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            self.assertEqual(out["argv"], ["pkexec", "calamares"])
            self.assertTrue(out["elevated"])
        self.assertIn("calamares:", log.read_text())

    def test_launch_missing_calamares_refused(self):
        if _REAL_CALAMARES and "/tmp" not in _REAL_CALAMARES:
            self.skipTest("real calamares present on PATH")
        stub(self.stub_dir, "pkexec", "import sys; sys.exit(0)\n")
        # stub_dir only (plus /usr/bin for env) — no calamares stub here,
        # but the earlier stub may exist in self.stub_dir from setUp? no.
        with self.assertRaises(inst.InstallerError) as ctx:
            inst.launch_installer(confirm=True)
        self.assertIn("calamares", str(ctx.exception))

    def test_recovery_info_integrates_phase6(self):
        text = inst.recovery_info()
        self.assertIn("dayo-backup-manager", text)
        self.assertIn("update-initramfs -u -k all", text)
        self.assertIn("nomodeset", text)
        self.assertIn("cannot be recovered", text)

    def test_battery_warning(self):
        bat = self.sysfs / "class/power_supply/BAT0"
        self._w(bat / "type", "Battery")
        self._w(bat / "status", "Discharging")
        self._w(bat / "capacity", "9")
        warnings = inst.battery_warnings()
        self.assertTrue(any("9%" in w for w in warnings))


if __name__ == "__main__":
    unittest.main(verbosity=2)
