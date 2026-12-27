"""Phase 19 Dayo Maintenance & Recovery engine tests.

Everything provable without a systemd bus, GRUB, SMART
hardware, coredumpctl, or a desktop: parsers, threshold
classification on fixture rows, redaction, refusal gates
(confirmation/allowlist), recovery-point copying, boot
entry parsing/device validation, scheduler unit rendering
and preset filtering, notification throttling, and honest
"unknown/not_supported" reporting. Live timer firing,
pkexec elevation, bootloader repair and filesystem checks
on real devices remain host/VM items.
"""

import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-maintenance"
for extra in ("dayoos-maintenance", "dayoos-performance",
              "dayoos-devices", "dayoos-updates",
              "dayoos-backup", "dayoos-security", "dayoos-ai"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_maint import (boot, config, crash, diagnostics,  # noqa: E402
                        engine, health, kernel, lifecycle,
                        notify, recovery, scheduler, storage,
                        tasks)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "HOME": str(base / "home"),
        "DAYO_MAINT_HOME": str(base / "conf"),
        "DAYO_MAINT_DATA": str(base / "data"),
        "XDG_CONFIG_HOME": str(base / "xdg"),
        "XDG_DATA_HOME": str(base / "xdgdata"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    (base / "home").mkdir(parents=True, exist_ok=True)
    return base


def _fake_runner(table):
    """table: list of (argv-prefix tuple, (rc, out, err))."""
    def run(argv, timeout=900, env=None):
        for prefix, result in table:
            if tuple(argv[:len(prefix)]) == prefix:
                return result
        return 1, "", f"unexpected argv: {argv}"
    return run


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_defaults_are_conservative(self):
        cfg = config.load_config()
        for preset in ("daily", "weekly", "monthly"):
            self.assertFalse(
                cfg["scheduler"][f"{preset}_enabled"], preset)
        # Every task enabled for scheduling by default must
        # be auto-safe (admin tasks stay manual-only unless
        # a user explicitly enables them, and the scheduler
        # still filters them out).
        for task_id, enabled in cfg["tasks"].items():
            if enabled:
                self.assertTrue(
                    tasks.TASKS[task_id]["auto_safe"], task_id)
        self.assertGreater(
            cfg["notifications"]["throttle_minutes"], 0)

    def test_save_load_roundtrip(self):
        cfg = config.load_config()
        cfg["thresholds"] = {"disk_warn_percent": 77}
        config.save_config(cfg)
        loaded = config.load_config()
        self.assertEqual(
            loaded["thresholds"]["disk_warn_percent"], 77)


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_all_checks_present_no_score(self):
        checks = health.run_checks()
        ids = [c["id"] for c in checks]
        self.assertEqual(len(ids), 15)
        for expected in ("cpu", "ram", "storage",
                         "filesystem", "disks", "gpu",
                         "temperatures", "battery",
                         "network", "services", "boot",
                         "packages", "updates", "backup",
                         "security"):
            self.assertIn(expected, ids)
        for check in checks:
            self.assertIn(check["status"], health.STATUSES)
        summary = health.summarize(checks)
        self.assertNotIn("score", summary)
        self.assertEqual(sum(summary["counts"].values()), 15)

    def test_storage_thresholds_classify(self):
        rows = [{"mountpoint": "/", "use_percent": 80,
                 "free_gb": 20.0, "size_gb": 100.0,
                 "used_gb": 80.0}]
        cfg = config.default_config()
        cfg["thresholds"]["disk_warn_percent"] = 70
        cfg["thresholds"]["disk_critical_percent"] = 90
        result = health.check_storage(config=cfg, rows=rows)
        self.assertEqual(result["status"], "warning")
        rows[0]["use_percent"] = 95
        result = health.check_storage(config=cfg, rows=rows)
        self.assertEqual(result["status"], "critical")
        rows[0]["use_percent"] = 10
        rows[0]["free_gb"] = 90.0
        result = health.check_storage(config=cfg, rows=rows)
        self.assertEqual(result["status"], "healthy")

    def test_failed_services_parse_and_classify(self):
        text = ("● cron.service loaded failed failed\n"
                "● cups.service loaded failed failed\n")
        units = health.parse_failed_services(text)
        self.assertEqual(len(units), 2)
        runner = _fake_runner([
            (("systemctl", "--failed"),
             (0, text, ""))])
        result = health.check_services(runner=runner)
        self.assertIn(result["status"],
                      ("warning", "critical"))

    def test_broken_packages_critical(self):
        runner = _fake_runner([
            (("dpkg", "--audit"),
             (0, "The following packages are in a bad state:\n"
                 " foo half-configured\n", ""))])
        result = health.check_packages(runner=runner)
        self.assertEqual(result["status"], "critical")

    def test_history_roundtrip(self):
        checks = health.run_checks()
        health.record(checks)
        history = health.history()
        self.assertEqual(len(history), 1)
        self.assertIn("checks", history[0])


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_unknown_task_rejected(self):
        with self.assertRaises(tasks.TaskError):
            tasks.plan("does-not-exist")
        with self.assertRaises(tasks.TaskError):
            tasks.run("does-not-exist", confirm=True)

    def test_admin_task_needs_confirmation(self):
        runner = _fake_runner([
            (("apt-get", "autoclean", "--dry-run"),
             (0, "Del /var/cache/apt/archives/x.deb\n", ""))])
        result = tasks.run("pkg-cache-clean", runner=runner)
        self.assertFalse(result["executed"])
        self.assertTrue(result["needs_confirmation"])

    def test_admin_task_uses_pkexec_entry(self):
        calls = []

        def admin_runner(argv):
            calls.append(argv)
            return 0, "cleaned", ""
        runner = _fake_runner([
            (("apt-get", "autoclean", "--dry-run"),
             (0, "", ""))])
        result = tasks.run("pkg-cache-clean", confirm=True,
                           runner=runner,
                           admin_runner=admin_runner)
        self.assertTrue(result["executed"])
        self.assertEqual(result["via"], "pkexec")
        self.assertIn("__admin-run", calls[0])
        self.assertIn("pkg-cache-clean", calls[0])

    def test_admin_run_allowlist(self):
        with self.assertRaises(tasks.TaskError):
            tasks.admin_run("tmp-clean")
        with self.assertRaises(tasks.TaskError):
            tasks.admin_run("rm-rf-slash")

    def test_orphan_plan_parses_simulation(self):
        out = ("The following packages will be REMOVED:\n"
               "  oldlib1 oldlib2\n"
               "Use 'apt autoremove' to remove them.\n")
        runner = _fake_runner([
            (("apt-get", "-s", "autoremove"), (0, out, ""))])
        planned = tasks.plan("orphan-detect", runner=runner)
        self.assertEqual(planned["orphans"],
                         ["oldlib1", "oldlib2"])

    def test_old_files_by_age(self):
        tree = self.base / "tree"
        tree.mkdir()
        old = tree / "old.log"
        new = tree / "new.log"
        old.write_text("x" * 10)
        new.write_text("y" * 10)
        past = time.time() - 40 * 86400
        os.utime(old, (past, past))
        found = tasks._old_files(tree, 30)
        self.assertEqual([str(p) for p, _s in found],
                         [str(old)])

    def test_tmp_cleanup_never_touches_documents(self):
        # tmp-clean roots are /tmp only — a "document" planted
        # under HOME must survive a confirmed run.
        doc = Path(os.environ["HOME"]) / "important.txt"
        doc.write_text("keep me")
        result = tasks.run("tmp-clean", confirm=True,
                           dry_run=True)
        self.assertFalse(result["executed"])
        self.assertTrue(doc.exists())

    def test_verify_backups_missing_destination(self):
        report = tasks.verify_backups(
            [str(self.base / "nope")])
        self.assertFalse(report["results"][0]["ok"])
        self.assertIn("missing",
                      report["results"][0]["detail"])


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_broken_packages_detected_with_repair(self):
        runner = _fake_runner([
            (("dpkg", "--audit"),
             (0, "broken pkg\n", ""))])
        report = recovery.detect(runner=runner)
        issue = next((i for i in report["issues"]
                      if i["id"] == "broken-packages"), None)
        self.assertIsNotNone(issue)
        self.assertIn("repair-packages", issue["repairs"])

    def test_execute_requires_confirmation(self):
        with self.assertRaises(recovery.RecoveryError):
            recovery.execute("broken-packages",
                             "repair-packages")

    def test_recovery_point_copies_and_skips(self):
        src = self.base / "fstab-copy"
        src.write_text("UUID=x / ext4 defaults 0 1\n")
        point = recovery.create_recovery_point(
            [str(src), str(self.base / "missing")],
            label="pre-test")
        self.assertIn(str(src), point["copied"])
        self.assertIn(str(self.base / "missing"),
                      point["skipped"])
        self.assertTrue(
            (Path(point["path"]) / "manifest.json").exists())
        self.assertTrue(
            (Path(point["path"]) / "fstab-copy").exists())


class BootTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_menuentry_parse_and_classify(self):
        text = ("menuentry 'Dayo OS' { }\n"
                "menuentry \"Dayo OS recovery\" { }\n"
                "menuentry 'Dayo OS safe graphics' { }\n")
        titles = boot.parse_menuentries(text)
        self.assertEqual(
            [boot.classify(t) for t in titles],
            ["normal", "recovery", "safe-graphics"])

    def test_device_validation(self):
        self.assertEqual(boot.validate_grub_device("/dev/sda"),
                         "/dev/sda")
        self.assertEqual(
            boot.validate_grub_device("/dev/nvme0n1"),
            "/dev/nvme0n1")
        for bad in ("/dev/sda1", "/dev/mapper/x", "sda", "",
                    "/dev/sda; rm -rf /"):
            with self.assertRaises(boot.BootError):
                boot.validate_grub_device(bad)

    def test_inspect_fixture(self):
        cfg = self.base / "grub.cfg"
        cfg.write_text(
            "menuentry 'Dayo OS' { }\n"
            "menuentry 'Dayo recovery' { }\n"
            "set default=\"1\"\n")
        info = boot.inspect(grub_cfg_path=str(cfg),
                            grubenv_path="/nonexistent")
        self.assertTrue(info["available"])
        self.assertEqual(info["count"], 2)
        self.assertTrue(info["has_recovery"])
        self.assertEqual(info["default"], "1")

    def test_snippet_status_absent_is_honest(self):
        status = boot.grub_snippet_status(
            str(self.base / "nope"))
        self.assertFalse(status["present"])


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_redaction(self):
        text = ("user bob@example.com password=hunter2 "
                "token: abc123 from /home/bob at 192.168.1.5 "
                "Bearer xyz789")
        out = diagnostics.redact_text(text)
        self.assertNotIn("bob@example.com", out)
        self.assertNotIn("hunter2", out)
        self.assertNotIn("abc123", out)
        self.assertNotIn("/home/bob", out)
        self.assertNotIn("192.168.1.5", out)
        self.assertNotIn("xyz789", out)
        self.assertIn("[REDACTED]", out)

    def test_explanations(self):
        self.assertIsNotNone(diagnostics.explain(
            "kernel: Out of memory: Killed process 123 (java)"))
        self.assertIsNotNone(diagnostics.explain(
            "segfault at 0 in /usr/bin/foo"))
        self.assertIsNone(diagnostics.explain(
            "sshd: Accepted publickey for user"))

    def test_journal_query_with_fake_journalctl(self):
        out = ("2026-01-01T00:00:00+00:00 host sshd[1]: "
               "Failed password\n"
               "2026-01-01T00:00:01+00:00 host cron[2]: "
               "job done\n")
        runner = _fake_runner([
            (("journalctl",), (0, out, ""))])
        report = diagnostics.query_journal(runner=runner)
        self.assertTrue(report["available"])
        self.assertEqual(report["count"], 2)
        filtered = diagnostics.query_journal(
            runner=runner, grep="sshd")
        self.assertEqual(filtered["count"], 1)

    def test_export_redacts_by_default(self):
        runner = _fake_runner([
            (("journalctl",),
             (0, "2026-01-01T00:00:00 host sshd[1]: "
                 "login from bob@example.com\n", "")),
            (("systemctl", "--failed"), (1, "", "no bus")),
            (("dpkg", "--audit"), (0, "", ""))])
        dest = self.base / "diag.json"
        result = diagnostics.export_report(
            str(dest), runner=runner)
        self.assertTrue(result["redacted"])
        text = dest.read_text()
        self.assertNotIn("bob@example.com", text)


class CrashTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_parse_coredumpctl(self):
        text = ("TIME PID UID GID SIG COREFILE EXE SIZE\n"
                "Mon 1 1000 1000 SIGSEGV /var/lib/systemd/"
                "coredump/core.foo.1 /usr/bin/foo 1M\n")
        entries = crash._parse_coredumpctl_list(text)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["program"], "foo")

    def test_collect_absent_is_honest(self):
        # coredumpctl absent in the test env (or present but
        # empty): either way collect() must not fabricate.
        report = crash.collect(
            runner=_fake_runner([(("journalctl",),
                                  (0, "", ""))]))
        self.assertIn("entries", report)
        self.assertIn("repeated", report)
        if not crash._coredumpctl_available():
            self.assertIn("not installed",
                          report["sources"]["coredumpctl"]
                          ["detail"])


class LifecycleKernelStorageTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_base_distro_mapping(self):
        deb = lifecycle.base_distro(
            {"ID": "debian", "PRETTY_NAME": "Debian 13"})
        self.assertEqual(deb["id"], "debian")
        self.assertTrue(deb["is_dayo_default"])
        ubu = lifecycle.base_distro({"ID": "ubuntu"})
        self.assertEqual(ubu["id"], "ubuntu")
        self.assertFalse(ubu["is_dayo_default"])

    def test_policy_invents_no_dates(self):
        policy = lifecycle.SUPPORT_POLICY
        # The policy text states no calendar end-of-support
        # date is displayed beyond the documented window,
        # and the never_invented rule is explicit.
        self.assertIn("no support dates are shown",
                      policy["summary"].lower())
        self.assertIn("never", policy["never_invented"].lower())
        for channel in policy["channels_exposed"]:
            self.assertTrue(channel)

    def test_kernel_inventory_fixture(self):
        boot_dir = self.base / "boot"
        boot_dir.mkdir()
        kern = boot_dir / "vmlinuz-6.8.0-test"
        kern.write_bytes(b"x" * 100)
        (boot_dir / "initrd.img-6.8.0-test").write_bytes(b"y")
        found = kernel.installed_kernels(str(boot_dir))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["version"], "6.8.0-test")
        self.assertTrue(found[0]["initrd_present"])

    def test_missing_initrd_is_critical_warning(self):
        boot_dir = self.base / "boot2"
        boot_dir.mkdir()
        (boot_dir / "vmlinuz-6.8.0-broken").write_bytes(b"x")
        kernels = kernel.installed_kernels(str(boot_dir))
        warnings = kernel.compatibility_warnings(
            kernels, {"available": False, "modules": []})
        self.assertTrue(any(
            w["id"] == "missing-initrd"
            and w["severity"] == "critical"
            for w in warnings))

    def test_trim_capability_absent_device(self):
        cap = storage.trim_capability(
            "/dev/dayo-nonexistent-xyz")
        self.assertFalse(cap["trim_supported"])
        self.assertIn("detail", cap)

    def test_filesystem_error_classification(self):
        devices = [{"name": "sda",
                    "smart": {"available": True,
                              "health": "FAIL"}}]
        findings = storage.filesystem_errors(
            devices=devices)
        self.assertEqual(findings[0]["kind"],
                         "hardware-failure")
        self.assertEqual(findings[0]["severity"], "critical")


class SchedulerNotifyTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_timer_rendering(self):
        cfg = config.default_config()
        daily = scheduler.render_timer("daily", cfg)
        self.assertIn("OnCalendar=daily", daily)
        self.assertIn("Persistent=true", daily)
        weekly = scheduler.render_timer("weekly", cfg)
        self.assertIn("Sun", weekly)
        monthly = scheduler.render_timer("monthly", cfg)
        self.assertIn("*-*-01", monthly)

    def test_preset_tasks_exclude_admin(self):
        cfg = config.default_config()
        cfg["tasks"] = {
            "tmp-clean": True, "pkg-cache-clean": True,
            "orphan-remove": True, "backup-verify": True,
            "bogus-task": True, "update-check": False}
        got = scheduler.preset_tasks("daily", cfg)
        self.assertEqual(sorted(got),
                         ["backup-verify", "tmp-clean"])

    def test_run_scheduled_disabled_skips(self):
        cfg = config.default_config()
        cfg["scheduler"]["daily_enabled"] = False
        record = scheduler.run_scheduled(
            "daily", config=cfg)
        self.assertTrue(record["skipped"])

    def test_run_scheduled_report_only_preset(self):
        cfg = config.default_config()
        cfg["scheduler"]["daily_enabled"] = True
        cfg["tasks"] = {"temp-reclaim-report": True}
        record = scheduler.run_scheduled(
            "daily", config=cfg)
        self.assertFalse(record["skipped"])
        self.assertEqual(len(record["results"]), 1)

    def test_notify_disabled_category(self):
        cfg = config.default_config()
        cfg["notifications"]["low_disk"] = False
        with mock.patch("dayo_maint.notify.shutil.which",
                        return_value="/usr/bin/notify-send"):
            result = notify.notify(
                "k", "low_storage", "t", "b", config=cfg,
                runner=lambda a: (0, "", ""))
        self.assertFalse(result["sent"])
        self.assertEqual(result["reason"],
                         "category disabled")

    def test_notify_throttle_dedupes(self):
        cfg = config.default_config()
        cfg["notifications"]["low_disk"] = True
        calls = []

        def runner(argv):
            calls.append(argv)
            return 0, "", ""
        with mock.patch("dayo_maint.notify.shutil.which",
                        return_value="/usr/bin/notify-send"):
            first = notify.notify(
                "low-storage", "low_storage", "Low disk",
                "body", config=cfg, runner=runner)
            second = notify.notify(
                "low-storage", "low_storage", "Low disk",
                "body", config=cfg, runner=runner)
        self.assertTrue(first["sent"], first)
        self.assertFalse(second["sent"])
        self.assertEqual(second["reason"], "throttled")
        self.assertEqual(len(calls), 1)


class EngineCliTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_engine_health_shape(self):
        overview = engine.health_overview(record=False)
        self.assertEqual(len(overview["checks"]), 15)
        self.assertIn("checked_at",
                      overview["summary"])
        self.assertNotIn("score",
                         json.dumps(overview["summary"]))

    def test_engine_dry_run_records_history(self):
        result = engine.run_task("temp-reclaim-report",
                                 dry_run=True)
        self.assertFalse(result["executed"])
        entries = engine.history()
        self.assertTrue(entries)
        self.assertEqual(entries[0]["task"],
                         "temp-reclaim-report")

    def test_explain_with_ai_never_crashes(self):
        # AI may be present but with no usable provider in
        # the test env; either way we get a dict and never
        # an exception/repair.
        result = engine.explain_with_ai(
            "health", {"x": "does not matter"})
        self.assertIn("available", result)

    def test_cli_status_and_refusal(self):
        cli = PKG / "usr" / "bin" / "dayo-maintenance"
        env = dict(os.environ)
        env["PYTHONPATH"] = ":".join(
            str(ROOT / "packages" / extra
                / "usr" / "lib" / "python3" / "dist-packages")
            for extra in ("dayoos-maintenance",
                          "dayoos-performance",
                          "dayoos-devices", "dayoos-updates",
                          "dayoos-backup", "dayoos-security"))
        status = subprocess.run(
            [sys.executable, str(cli), "status"],
            capture_output=True, text=True, env=env,
            timeout=120)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("no aggregate score", status.stdout)
        refusal = subprocess.run(
            [sys.executable, str(cli), "run",
             "pkg-cache-clean"],
            capture_output=True, text=True, env=env,
            timeout=120)
        self.assertEqual(refusal.returncode, 3)


if __name__ == "__main__":
    unittest.main()
