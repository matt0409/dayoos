"""Tests for the Dayo Update Center engine (Phase 11).

Exercises classification, settings, notifications, package-center
guards and maintenance parsing against stub apt/dpkg/flatpak tools.
Real installs are never attempted: mutating paths are proven to stop
at confirmation/admin gates (the sandbox user is unprivileged), and
the App Center engine's own transaction tests cover the rest.
"""

import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PKG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "usr" / "lib" / "python3" / "dist-packages"))
sys.path.insert(0, str(_PKG / "dayoos-appcenter" / "usr" / "lib" / "python3" / "dist-packages"))
sys.path.insert(0, str(_PKG / "dayoos-compat" / "usr" / "lib" / "python3" / "dist-packages"))
sys.path.insert(0, str(_PKG / "dayoos-backup" / "usr" / "lib" / "python3" / "dist-packages"))

from dayo_appcenter import engine as ac  # noqa: E402
from dayo_updates import engine as upd  # noqa: E402

IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def stub(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/usr/bin/env python3\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


APT_STUB = '''
import sys
args = sys.argv[1:]
if args[:2] == ["list", "--upgradable"]:
    print("Listing... Done")
    print("libssl3/trixie-security 3.0.16-1 amd64 [upgradable from: 3.0.11-1]")
    print("curl/trixie 8.5.0-2 amd64 [upgradable from: 8.5.0-1]")
    print("openssl/trixie-security 3.0.16-1 amd64 [upgradable from: 3.0.11-1]")
else:
    print("stub apt unhandled", args, file=sys.stderr); sys.exit(2)
'''

APT_CACHE_STUB = '''
import sys, re
args = sys.argv[1:]
POLICY = {
 "libssl3": ("""libssl3:
  Installed: 3.0.11-1
  Candidate: 3.0.16-1
  Version table:
     *** 3.0.16-1 500
        500 http://security.debian.org/debian-security trixie-security/updates/main amd64 Packages
        500 http://deb.debian.org/debian trixie/main amd64 Packages
     3.0.11-1 500
        500 http://deb.debian.org/debian trixie/main amd64 Packages"""),
 "curl": ("""curl:
  Installed: 8.5.0-1
  Candidate: 8.5.0-2
  Version table:
     *** 8.5.0-2 500
        500 http://deb.debian.org/debian trixie/main amd64 Packages
     8.5.0-1 500
        500 http://deb.debian.org/debian trixie/main amd64 Packages"""),
 "openssl": ("""openssl:
  Installed: 3.0.11-1
  Candidate: 3.0.16-1
  Version table:
     *** 3.0.16-1 500
        500 http://archive.ubuntu.com/ubuntu resolute-security/main amd64 Packages
     3.0.11-1 500
        500 http://archive.ubuntu.com/ubuntu resolute/main amd64 Packages"""),
}
if args[:1] == ["policy"]:
    name = args[1]
    if name in POLICY:
        print(POLICY[name])
    elif name in ("wine64", "wine"):
        print(f"{name}:\\n  Candidate: 9.0~repack-4build3")
    else:
        print(f"{name}:\\n  Candidate: 1.0-1")
elif args[:1] == ["search"]:
    print("curl")
elif args[:1] == ["show"]:
    name = args[1]
    print(f"Package: {name}\\nVersion: 1.2.3\\nArchitecture: amd64\\n"
          "Maintainer: Example <e@example.com>\\nInstalled-Size: 512\\n"
          f"Description: The {name} package")
elif args[:1] == ["pkgnames"]:
    print("curl")
else:
    print("stub apt-cache unhandled", args, file=sys.stderr); sys.exit(2)
'''

APT_GET_STUB = '''
import sys
args = sys.argv[1:]
if args[:1] == ["update"]:
    print("Hit:1 http://deb.debian.org/debian trixie InRelease")
elif args[:3] == ["-s", "autoremove", "-x"] or args[:2] == ["-s", "autoremove"]:
    print("Reading package lists... Done")
    print("The following packages will be REMOVED:")
    print("  oldlib oldtool")
    print("Remv oldlib [1.0] [curl:amd64 ]")
    print("Remv oldtool [2.0] []")
elif args[:1] in (["install"], ["remove"], ["autoremove"], ["clean"]):
    print("stub apt-get " + " ".join(args))
else:
    print("stub apt-get unhandled", args, file=sys.stderr); sys.exit(2)
'''

DPKG_QUERY_STUB = '''
rows = [
    ("install ok installed", "libc6", "2.40-3", "amd64", "12000", "yes", "required"),
    ("install ok installed", "curl", "8.5.0-1", "amd64", "300", "", "standard"),
    ("install ok installed", "linux-image-6.12.0-test", "6.12.0-1", "amd64", "50000", "", "optional"),
    ("install ok installed", "dayoos-base", "1.0.0-1", "all", "10", "", "optional"),
    ("deinstall ok config-files", "oldpkg", "1.0", "amd64", "0", "", "optional"),
]
for r in rows:
    print("\\t".join(r))
'''

DPKG_STUB = '''
import sys
if sys.argv[1:] == ["--audit"]:
    sys.exit(0)
print("stub dpkg", sys.argv[1:], file=sys.stderr); sys.exit(2)
'''

FLATPAK_STUB = '''
import sys
args = sys.argv[1:]
if args[:1] == ["--version"]:
    print("Flatpak 1.16.0")
elif args[:1] == ["list"]:
    print("Okular\\torg.kde.okular\\t24.08\\t1 MB")
elif "remote-ls" in args:
    print("org.kde.okular\\tOkular\\t24.08")
elif args[:1] == ["search"]:
    print("Name\\tDescription\\tApplication ID")
    print("Okular\\tDoc viewer\\torg.kde.okular")
elif args[:1] in (["update"], ["repair"]):
    print("done")
else:
    print("stub flatpak unhandled", args, file=sys.stderr); sys.exit(2)
'''


class UpdatesTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-updates-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.stub_dir = self.tmp / "bin"
        self.config_home = self.tmp / "xdg-config"
        self.state_home = self.tmp / "xdg-state"
        self.data_home = self.tmp / "xdg-data"
        self.proc = self.tmp / "proc"
        self.archives = self.tmp / "apt-archives"
        for d in (self.stub_dir, self.config_home, self.state_home,
                  self.data_home, self.proc, self.archives):
            d.mkdir(parents=True, exist_ok=True)
        (self.archives / "curl_8.deb").write_bytes(b"x" * 1000)
        (self.archives / "openssl_3.deb").write_bytes(b"y" * 500)
        (self.proc / "sys/kernel").mkdir(parents=True)
        (self.proc / "sys/kernel/osrelease").write_text("6.12.0-test\n")
        self.notify_log = self.tmp / "notify.log"
        self.systemctl_log = self.tmp / "systemctl.log"
        self._old = {k: os.environ.get(k) for k in
                     ("PATH", "XDG_CONFIG_HOME", "XDG_STATE_HOME",
                      "XDG_DATA_HOME", "DAYO_PROC", "DAYO_APT_ARCHIVES",
                      "DAYO_AUTO_SECURITY_MARKER", "DAYO_OS_RELEASE",
                      "DAYO_REBOOT_REQUIRED", "DAYO_DPKG_LOCK")}
        os.environ.update({
            "XDG_CONFIG_HOME": str(self.config_home),
            "XDG_STATE_HOME": str(self.state_home),
            "XDG_DATA_HOME": str(self.data_home),
            "DAYO_PROC": str(self.proc),
            "DAYO_APT_ARCHIVES": str(self.archives),
            "DAYO_AUTO_SECURITY_MARKER": str(self.tmp / "etc-dayo" / "auto-security.enabled"),
            "DAYO_OS_RELEASE": str(self.tmp / "os-release"),
            "DAYO_REBOOT_REQUIRED": str(self.tmp / "reboot-required"),
            "DAYO_DPKG_LOCK": str(self.tmp / "dpkg-lock-frontend"),
        })
        (self.tmp / "os-release").write_text(
            'PRETTY_NAME="Dayo OS 1.0 (trixie)"\nVERSION_ID="13"\n'
            'BUILD_ID="20261227"\nID=dayoos\n')
        self.addCleanup(self._restore)
        stub(self.stub_dir, "apt", APT_STUB)
        stub(self.stub_dir, "apt-cache", APT_CACHE_STUB)
        stub(self.stub_dir, "apt-get", APT_GET_STUB)
        stub(self.stub_dir, "dpkg-query", DPKG_QUERY_STUB)
        stub(self.stub_dir, "dpkg", DPKG_STUB)
        stub(self.stub_dir, "flatpak", FLATPAK_STUB)
        stub(self.stub_dir, "notify-send",
             f"open({str(self.notify_log)!r}, 'a').write(' '.join(__import__('sys').argv[1:]) + '\\n')\n")
        stub(self.stub_dir, "systemctl",
             f"open({str(self.systemctl_log)!r}, 'a').write(' '.join(__import__('sys').argv[1:]) + '\\n')\n")
        os.environ["PATH"] = f"{self.stub_dir}:{self._old.get('PATH', '')}"

    def _restore(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


class ClassificationTests(UpdatesTestCase):
    def test_security_classification_by_policy(self):
        result = upd.check_updates()
        by_name = {u["name"]: u for u in result["apt"]}
        self.assertEqual(result["security_count"], 2)
        self.assertTrue(by_name["libssl3"]["security"])
        self.assertIn("security.debian.org",
                      by_name["libssl3"]["security_source"])
        self.assertFalse(by_name["curl"]["security"])
        self.assertTrue(by_name["openssl"]["security"])
        self.assertIn("resolute-security",
                      by_name["openssl"]["security_source"])

    def test_classify_without_policy_tool(self):
        # Suite fast-path still classifies when policy gives nothing.
        source = upd.security_source("nosuchpkg", "1.0", "trixie-security")
        self.assertEqual(source, "suite:trixie-security")


class SettingsNotifyTests(UpdatesTestCase):
    def test_settings_roundtrip_and_unknown_key(self):
        settings = upd.load_settings()
        self.assertFalse(settings["auto_check"])
        settings["auto_check"] = True
        settings["interval_hours"] = 12
        upd.save_settings(settings)
        self.assertEqual(upd.load_settings()["interval_hours"], 12)
        with self.assertRaises(upd.UpdateError):
            upd.save_settings({"bogus": 1})

    def test_notify_dedup_and_settings_gate(self):
        first = upd.notify("T", "B", key="updates")
        self.assertTrue(first["sent"])
        second = upd.notify("T", "B", key="updates")
        self.assertFalse(second["sent"])
        self.assertIn("duplicate suppressed", second["reason"])
        logged = self.notify_log.read_text()
        self.assertEqual(logged.count("Dayo Update Center"), 1)
        settings = upd.load_settings()
        settings["notify_available"] = False
        upd.save_settings(settings)
        gated = upd.notify("T", "B", key="updates")
        self.assertFalse(gated["sent"])
        self.assertIn("disabled in settings", gated["reason"])


class GateTests(UpdatesTestCase):
    def test_refresh_requires_confirm_then_admin(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.refresh_metadata()
        if not IS_ROOT:
            with self.assertRaises(upd.UpdateError) as ctx:
                upd.refresh_metadata(confirm=True)
            self.assertIn("administrator", str(ctx.exception))

    def test_install_updates_gates(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.install_updates()
        if not IS_ROOT:
            with self.assertRaises(upd.UpdateError):
                upd.install_updates(confirm=True, security_only=True)

    def test_repair_and_clean_gates(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.repair_packages()
        with self.assertRaises(upd.ConfirmationRequired):
            upd.clean_cache()
        if not IS_ROOT:
            with self.assertRaises(upd.UpdateError):
                upd.repair_packages(confirm=True)


class PackageCenterTests(UpdatesTestCase):
    def test_installed_packages_parsing(self):
        pkgs = {p["name"]: p for p in upd.installed_packages()}
        self.assertEqual(pkgs["libc6"]["essential"], True)
        self.assertEqual(pkgs["curl"]["priority"], "standard")
        self.assertNotIn("oldpkg", pkgs)  # config-files only, not installed

    def test_protection_rules(self):
        self.assertIn("Essential", upd.protection_reason("libc6"))
        self.assertIn("running kernel",
                      upd.protection_reason("linux-image-6.12.0-test"))
        self.assertIn("meta-package", upd.protection_reason("dayoos-base"))
        self.assertIsNone(upd.protection_reason("curl"))

    def test_remove_package_guards(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.remove_package("curl")
        with self.assertRaises(upd.UpdateError) as ctx:
            upd.remove_package("libc6", confirm=True)
        self.assertIn("Essential", str(ctx.exception))
        if not IS_ROOT:
            with self.assertRaises(Exception) as ctx:
                upd.remove_package("curl", confirm=True)
            self.assertIn("administrator", str(ctx.exception).lower())

    def test_orphans_and_cache(self):
        orphans = upd.orphan_packages()
        self.assertTrue(orphans["available"])
        self.assertEqual([o["name"] for o in orphans["orphans"]],
                         ["oldlib", "oldtool"])
        info = upd.cache_info()
        self.assertEqual(info["deb_count"], 2)
        self.assertEqual(info["bytes"], 1500)


class MaintenanceMiscTests(UpdatesTestCase):
    def test_db_health_and_reboot_required(self):
        health = upd.db_health()
        self.assertTrue(health["audit"]["healthy"])
        self.assertFalse(health["lock"]["exists"])
        self.assertFalse(upd.reboot_required()["required"])
        marker = Path(os.environ["DAYO_REBOOT_REQUIRED"])
        marker.write_text("restart needed\n")
        marker.with_name("reboot-required.pkgs").write_text("linux-image-6.12\n")
        result = upd.reboot_required()
        self.assertTrue(result["required"])
        self.assertEqual(result["packages"], ["linux-image-6.12"])

    def test_release_info_honest_channels(self):
        info = upd.release_info()
        self.assertEqual(info["build_id"], "20261227")
        self.assertEqual(info["channel"], "stable")
        self.assertIn("not configured", info["channels_note"])
        self.assertIn("Dayo OS 1.0", info["name"])

    def test_transactions_and_bad_retry(self):
        ac.record_history({"action": "update", "format": "apt",
                           "id": "curl", "result": "success",
                           "detail": "ok"})
        ac.record_history({"action": "install", "format": "apt",
                           "id": "htop", "result": "failed",
                           "detail": "boom"})
        result = upd.transactions()
        self.assertEqual(result["counts"]["success"], 1)
        self.assertEqual(result["counts"]["failed"], 1)
        self.assertFalse(result["lock"]["held"])
        with self.assertRaises(upd.UpdateError):
            upd.retry_transaction(99, confirm=True)
        with self.assertRaises(upd.ConfirmationRequired):
            upd.retry_transaction(0)


class SchedulerRuntimeTests(UpdatesTestCase):
    def test_enable_auto_check(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.enable_auto_check()
        out = upd.enable_auto_check(confirm=True)
        self.assertTrue(out["enabled"])
        self.assertTrue(upd.load_settings()["auto_check"])
        self.assertIn("dayoos-update-check.timer",
                      self.systemctl_log.read_text())

    def test_auto_security_admin_gate(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.set_auto_security(True)
        if not IS_ROOT:
            with self.assertRaises(upd.UpdateError) as ctx:
                upd.set_auto_security(True, confirm=True)
            self.assertIn("administrator", str(ctx.exception))

    def test_compat_runtime_versions(self):
        runtimes = upd.compat_runtime_versions()
        self.assertIn("wine", runtimes)
        self.assertIn("waydroid", runtimes)
        self.assertIn("note", runtimes["proton"])
        self.assertIn("EXPERIMENTAL", runtimes["darling"]["note"])

    def test_preupdate_backup_refusals(self):
        with self.assertRaises(upd.ConfirmationRequired):
            upd.preupdate_backup()
        if not IS_ROOT:
            with self.assertRaises(Exception):
                upd.preupdate_backup(confirm=True)

    def test_rollback_guidance_honest(self):
        text = upd.rollback_guidance()
        self.assertIn("Rollback on Dayo OS", text)
        self.assertIn("Backup Manager", text)

    def test_check_and_notify_flow(self):
        result = upd.check_and_notify()
        self.assertEqual(result["summary"]["security_count"], 2)
        self.assertTrue(any(n.get("sent") for n in result["notifications"]))
        self.assertIn("security updates available",
                      self.notify_log.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
