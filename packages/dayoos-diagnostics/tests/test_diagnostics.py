"""Phase 27 tests — Dayo System Diagnostics.

Live /proc reads are shape-checked; parsers/builders are
fixture- and fake-runner-proven. Signal tests use a
spawned `sleep` child (killed by us) plus injected fake
killers — no real process is harmed. Service actions use
fake runners (sandbox has no systemd bus).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
PKG_LIB = HERE.parents[1] / "usr" / "lib" / "python3" \
    / "dist-packages"
sys.path.insert(0, str(PKG_LIB))

from dayo_diag import alerts, boot, config, crash  # noqa: E402
from dayo_diag import engine, health, logs, processes  # noqa: E402
from dayo_diag import reports, sensors, services, sysinfo  # noqa: E402

PKG_ROOT = HERE.parents[1]
BIN = PKG_ROOT / "usr" / "bin"


class TempCase(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo27-"))
        os.environ["HOME"] = str(self.tmp / "home")
        (self.tmp / "home").mkdir(parents=True)
        os.environ["DAYO_DIAG_HOME"] = str(self.tmp / "cfg")
        os.environ["DAYO_DIAG_DATA"] = str(self.tmp / "data")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)
        shutil.rmtree(self.tmp, ignore_errors=True)


def fake_runner(rc=0, out="", err=""):
    calls = []

    def run(argv, timeout=None):
        calls.append(argv)
        return rc, out, err

    run.calls = calls
    return run


class TestConfig(TempCase):
    def test_defaults_and_worst(self):
        state = config.load_state()
        self.assertTrue(state["alerts_enabled"])
        self.assertEqual(
            config.worst_status(["normal", "warning"]),
            "warning")
        self.assertEqual(
            config.worst_status(["normal", "unknown"]),
            "normal")
        self.assertEqual(
            config.worst_status(["unknown"]), "unknown")
        self.assertEqual(
            config.worst_status(["critical", "warning"]),
            "critical")
        self.assertEqual(config.worst_status([]),
                         "unknown")


STAT_FIXTURE = """cpu  100 0 100 800 0 0 0 0 0 0
cpu0 50 0 50 400 0 0 0 0 0 0
cpu1 50 0 50 400 0 0 0 0 0 0
btime 1700000000
ctxt 12345
processes 999
"""


class TestSysinfo(TempCase):
    def test_cpu_parse_and_percents(self):
        parsed = sysinfo.parse_cpu_stat(STAT_FIXTURE)
        self.assertEqual(parsed["btime"], 1700000000)
        self.assertIn("cpu0", parsed["cores"])
        # busy doubling: identical idle proportion -> 20%
        later = """cpu  200 0 200 1200 0 0 0 0 0 0
cpu0 100 0 100 500 0 0 0 0 0 0
cpu1 100 0 100 700 0 0 0 0 0 0
btime 1700000000
"""
        parsed2 = sysinfo.parse_cpu_stat(later)
        pcts = sysinfo.cpu_percents(parsed, parsed2)
        self.assertEqual(pcts["aggregate_pct"], 33.3)
        self.assertEqual(pcts["cores"]["cpu0"], 50.0)
        self.assertEqual(pcts["cores"]["cpu1"], 25.0)

    def test_load_psi_oom_parsers(self):
        load = sysinfo.load_average()
        self.assertIn("load1", load)
        psi = sysinfo.psi_pressure()
        self.assertIn("available", psi)
        oom = sysinfo.oom_counters()
        self.assertIn("oom_kill", oom)

    def test_cpu_model_live_or_unknown(self):
        model = sysinfo.cpu_model()
        self.assertIn("model", model)
        self.assertIn("logical_cpus", model)

    def test_netdev_rates_math(self):
        prev = {"eth0": {"rx_bytes": 1000, "rx_packets": 1,
                         "rx_errors": 0, "rx_dropped": 0,
                         "tx_bytes": 500, "tx_packets": 1,
                         "tx_errors": 0, "tx_dropped": 0}}
        curr = {"eth0": {"rx_bytes": 3000, "rx_packets": 2,
                         "rx_errors": 1, "rx_dropped": 0,
                         "tx_bytes": 1500, "tx_packets": 2,
                         "tx_errors": 0, "tx_dropped": 2}}
        rates = sysinfo.net_rates(prev, curr, 2.0)
        self.assertEqual(rates["eth0"]["down_bps"], 1000)
        self.assertEqual(rates["eth0"]["up_bps"], 500)
        self.assertEqual(
            rates["eth0"]["rx_errors_delta"], 1)

    def test_batteries_fixture(self):
        root = self.tmp / "sys"
        bat = root / "class/power_supply/BAT0"
        bat.mkdir(parents=True)
        (bat / "type").write_text("Battery\n")
        (bat / "capacity").write_text("77\n")
        (bat / "status").write_text("Discharging\n")
        (bat / "present").write_text("1\n")
        (bat / "cycle_count").write_text("120\n")
        result = sysinfo.batteries(sys_root=str(root))
        self.assertTrue(result["available"])
        self.assertEqual(
            result["batteries"][0]["capacity_pct"], 77)
        self.assertEqual(
            result["batteries"][0]["cycle_count"], 120)


class TestSensors(TempCase):
    def _hwmon_fixture(self):
        root = self.tmp / "sys"
        dev = root / "class/hwmon/hwmon0"
        dev.mkdir(parents=True)
        (dev / "name").write_text("coretemp\n")
        (dev / "temp1_label").write_text("Core 0\n")
        (dev / "temp1_input").write_text("55000\n")
        (dev / "temp1_crit").write_text("100000\n")
        (dev / "fan1_input").write_text("1200\n")
        (dev / "in0_input").write_text("12000\n")
        zone = root / "class/thermal/thermal_zone0"
        zone.mkdir(parents=True)
        (zone / "type").write_text("x86_pkg_temp\n")
        (zone / "temp").write_text("60000\n")
        (zone / "trip_point_0_temp").write_text("90000\n")
        return str(root)

    def test_hwmon_and_thermal_fixture(self):
        root = self._hwmon_fixture()
        hw = sensors.hwmon_sensors(root)
        self.assertTrue(hw["available"])
        temps = hw["devices"][0]["temperatures"]
        self.assertEqual(temps[0]["celsius"], 55.0)
        self.assertEqual(temps[0]["crit_celsius"], 100.0)
        self.assertEqual(
            hw["devices"][0]["fans"][0]["rpm"], 1200)
        self.assertEqual(
            hw["devices"][0]["voltages"][0]["volts"],
            12.0)
        zones = sensors.thermal_zones(root)
        self.assertEqual(zones["zones"][0]["celsius"],
                         60.0)
        hottest = sensors.hottest_readings(
            sensors.all_sensors(root))
        self.assertEqual(max(h["celsius"] for h in hottest),
                         60.0)

    def test_absent_is_unknown_not_zero(self):
        empty = self.tmp / "emptysys"
        empty.mkdir()
        result = sensors.all_sensors(str(empty))
        self.assertFalse(result["any_available"])
        self.assertIn("no sensor", result["detail"])


class TestProcesses(TempCase):
    def test_parse_stat_with_spaces_in_comm(self):
        # fields after ')': state ppid pgrp session tty ...
        fields = ["S"] + ["0"] * 40
        fields[11] = "150"   # utime index in tail fields
        fields[12] = "50"
        fields[19] = "12345"  # starttime tail index
        text = f"42 (my weird proc) " + " ".join(fields)
        parsed = processes.parse_stat_text(text)
        self.assertEqual(parsed["pid"], 42)
        self.assertEqual(parsed["comm"], "my weird proc")
        self.assertEqual(parsed["utime"], 150)

    def test_live_list_contains_self(self):
        listing = processes.list_processes()
        self.assertGreater(listing["count"], 0)
        pids = [p["pid"] for p in listing["processes"]]
        self.assertIn(os.getpid(), pids)
        mine = next(p for p in listing["processes"]
                    if p["pid"] == os.getpid())
        self.assertTrue(mine["protected"])
        self.assertIn("owner", mine)

    def test_details_shape(self):
        details = processes.process_details(os.getpid())
        self.assertEqual(details["pid"], os.getpid())
        self.assertIn("children", details)
        self.assertIn("ppid", details)

    def test_signal_protections(self):
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(1, "TERM",
                                  confirm=True)
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(os.getpid(), "TERM",
                                  confirm=True)
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(999999, "TERM")
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(999999, "TERM",
                                  confirm=True)
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(999999, "KILL",
                                  confirm=True)
        with self.assertRaises(processes.ProcessError):
            processes.send_signal(999999, "BOGUS",
                                  confirm=True)

    def test_signal_real_child(self):
        child = subprocess.Popen(["sleep", "30"])
        try:
            result = processes.send_signal(
                child.pid, "TERM", confirm=True)
            self.assertTrue(result["signalled"])
            child.wait(timeout=5)
            self.assertIsNotNone(child.returncode)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)

    def test_renice_honest_failure_for_root_proc(self):
        result = processes.renice(1, 10, confirm=True)
        self.assertFalse(result["applied"])
        self.assertIn("pkexec", result["detail"])


class TestServices(TempCase):
    def test_argv_and_validation(self):
        argv = services.action_argv("restart",
                                    "sshd.service")
        self.assertEqual(argv[1], "restart")
        self.assertIn("sshd.service", argv)
        with self.assertRaises(services.ServiceError):
            services.action_argv("restart",
                                 "bad; rm -rf /")
        with self.assertRaises(services.ServiceError):
            services.action_argv("explode", "x.service")
        self.assertTrue(services.is_critical(
            "systemd-logind.service"))
        self.assertFalse(services.is_critical(
            "myapp.service"))

    def test_perform_requires_confirm_and_runs(self):
        with self.assertRaises(services.ServiceError):
            services.perform_action("stop",
                                    "sshd.service")
        runner = fake_runner(0, "", "")
        result = services.perform_action(
            "restart", "myapp.service", confirm=True,
            runner=runner)
        self.assertTrue(result["performed"])
        self.assertEqual(runner.calls[0][1], "restart")

    def test_list_parse_and_failed(self):
        payload = json.dumps([
            {"unit": "a.service", "load": "loaded",
             "active": "active", "sub": "running",
             "description": "A"},
            {"unit": "systemd-journald.service",
             "load": "loaded", "active": "failed",
             "sub": "failed", "description": "J"},
        ])
        runner = fake_runner(0, payload, "")
        listing = services.list_units(runner=runner)
        self.assertTrue(listing["available"])
        self.assertEqual(listing["failed_count"], 1)
        self.assertTrue(listing["units"][1]["critical"])

    def test_no_bus_reports_unavailable(self):
        runner = fake_runner(
            1, "", "Failed to connect to bus: No such "
                   "file or directory")
        listing = services.list_units(runner=runner)
        self.assertFalse(listing["available"])
        self.assertIn("bus", listing["detail"])


JOURNAL_SAMPLE = (
    "2026-12-27T10:00:01+0800 host1 sshd[123]: Failed "
    "password for root from 10.0.0.1 port 5555 ssh2\n"
    "2026-12-27T10:00:02+0800 host1 sshd[123]: Failed "
    "password for root from 10.0.0.2 port 5556 ssh2\n"
    "2026-12-27T10:00:03+0800 host1 kernel: snd_hda "
    "error -5\n")


class TestLogs(TempCase):
    def test_parse_and_severity(self):
        entry = logs.parse_journal_line(
            "2026-12-27T10:00:01+0800 host1 sshd[123]: "
            "hello world")
        self.assertEqual(entry["unit"], "sshd")
        self.assertEqual(entry["pid"], 123)
        self.assertEqual(logs.severity_of("Failed x"),
                         "err")
        self.assertEqual(logs.severity_of("ok"), "info")

    def test_query_fake_runner_and_groups(self):
        runner = fake_runner(0, JOURNAL_SAMPLE, "")
        result = logs.query_journal(runner=runner)
        self.assertTrue(result["available"])
        self.assertEqual(result["count"], 3)
        groups = logs.group_entries(result["entries"])
        self.assertEqual(groups["total_entries"], 3)
        top = groups["groups"][0]
        self.assertEqual(top["count"], 2)
        self.assertEqual(top["unit"], "sshd")

    def test_argv_validation(self):
        with self.assertRaises(logs.LogError):
            logs.journal_argv(priority="bogus")
        argv = logs.journal_argv(priority="err",
                                 unit="sshd.service",
                                 boot=True)
        self.assertIn("-p", argv)
        self.assertIn("-b", argv)

    def test_redact(self):
        redacted = logs.redact(
            "connect password=hunter2 token: abc123")
        self.assertNotIn("hunter2", redacted)
        self.assertIn("[redacted]", redacted.lower())

    def test_kernel_log_fake(self):
        out = ("[Mon Dec 27 10:00:00 2026] Linux version\n"
               "[Mon Dec 27 10:00:01 2026] USB error -5\n")
        runner = fake_runner(0, out, "")
        result = logs.kernel_log(runner=runner)
        self.assertTrue(result["available"])
        self.assertEqual(result["count"], 2)
        self.assertEqual(
            result["entries"][1]["severity"], "err")


BLAME_SAMPLE = """   349ms initrd-switch-root.service
     2.345s systemd-udevd.service
    45.100s slowthing.service
"""
TIME_SAMPLE = """Startup finished in 12.345s (kernel) + 8.900s (userspace) = 21.245s
firmware time: 1.200s
loader time: 300ms
"""


class TestBoot(TempCase):
    def test_parse_time(self):
        parsed = boot.parse_analyze_time(TIME_SAMPLE)
        self.assertEqual(parsed["total_s"], 21.245)
        self.assertEqual(parsed["kernel_s"], 12.345)
        self.assertEqual(parsed["firmware_s"], 1.2)
        self.assertEqual(parsed["loader_s"], 0.3)

    def test_parse_blame_sorted_and_slow(self):
        rows = boot.parse_blame(BLAME_SAMPLE)
        self.assertEqual(rows[0]["unit"],
                         "slowthing.service")
        self.assertEqual(rows[0]["seconds"], 45.1)

    def test_fake_runner_report_shape(self):
        def runner(argv, timeout=None):
            if "blame" in argv:
                return 0, BLAME_SAMPLE, ""
            if "critical-chain" in argv:
                return 0, ("● multi-user.target\n"
                           "    └─sshd.service\n"), ""
            if "time" in argv:
                return 0, TIME_SAMPLE, ""
            if "--list-boots" in argv:
                return 0, (" 0 abcdef0123456789 "
                           "Mon 2026-12-27 10:00:00 "
                           "Mon 2026-12-27 10:05:00\n"), ""
            return 1, "", "?"
        report = boot.boot_report(runner=runner)
        self.assertTrue(report["times"]["available"])
        self.assertEqual(
            report["blame"]["slow_services"][0]["unit"],
            "slowthing.service")
        self.assertTrue(any(
            "slowthing" in rec
            for rec in report["recommendations"]))


class TestHealthCrash(TempCase):
    def test_health_shape_no_score(self):
        result = health.run_health_check(save=False)
        self.assertIn(result["overall"],
                      config.STATUSES)
        self.assertIsInstance(result["checks"], list)
        self.assertIn("unknown_checks", result)
        self.assertIsInstance(result["summary"], dict)
        self.assertNotIn("score", result)
        ids = [c["id"] for c in result["checks"]]
        self.assertIn("memory_pressure", ids)

    def test_health_history_roundtrip(self):
        health.run_health_check(save=True)
        history = health.read_history()
        self.assertGreaterEqual(len(history), 1)
        self.assertIn("overall", history[-1])

    def test_crash_categorize_and_analyze(self):
        self.assertEqual(
            crash.categorize("process segfaulted"),
            "segfault")
        self.assertEqual(
            crash.categorize("Out of memory: killed "
                             "process 123"),
            "oom-kill")
        self.assertEqual(
            crash.categorize("kernel panic - not "
                             "syncing"),
            "kernel-panic")
        outcome = crash.analyze()
        self.assertIn("entries", outcome)
        self.assertIn("suggestions", outcome)


class TestReports(TempCase):
    def _payload(self):
        return {
            "_hostname": "testhost",
            "_kernel": "6.12.0",
            "os": {"os": "Dayo OS", "note": "password="
                                           "hunter2"},
            "errors": {"log": "token: abc123secret"},
        }

    def test_render_redacts_everywhere(self):
        report = reports.build_report(self._payload())
        for fmt in ("txt", "json", "html"):
            rendered = reports.render(report, fmt)
            self.assertNotIn("hunter2",
                             rendered["content"])
            self.assertNotIn("abc123secret",
                             rendered["content"])
            self.assertIn("[redacted]",
                          rendered["content"].lower())

    def test_unknown_section_rejected(self):
        with self.assertRaises(reports.ReportError):
            reports.build_report(
                self._payload(), selected=["bogus"])

    def test_export_writes_file(self):
        report = reports.build_report(self._payload())
        target = self.tmp / "rep" / "diag.txt"
        result = reports.export(report, target)
        self.assertTrue(target.exists())
        self.assertGreater(result["bytes"], 0)

    def test_pdf_honest(self):
        report = reports.build_report(self._payload())
        rendered = reports.render(report, "pdf")
        if not rendered.get("available"):
            self.assertIn("converter",
                          rendered["detail"])
        target = self.tmp / "x.pdf"
        if not rendered.get("available"):
            with self.assertRaises(reports.ReportError):
                reports.export(report, target, fmt="pdf")


class TestAlerts(TempCase):
    def test_dedup_with_injected_health(self):
        fake_health = {
            "overall": "warning",
            "checks": [
                {"id": "storage", "label": "Storage",
                 "status": "warning",
                 "detail": "low space"},
                {"id": "cpu", "label": "CPU",
                 "status": "critical",
                 "detail": "pegged"},
            ],
        }
        with mock.patch.object(
                alerts.crash, "analyze",
                return_value={"count": 0,
                              "entries": []}):
            first = alerts.evaluate(
                health_result=fake_health, send=False)
            keys = sorted(i["key"]
                          for i in first["fresh"])
            self.assertIn("critical:cpu", keys)
            self.assertIn("warn:storage", keys)
            # seed sent-log, re-evaluate -> suppressed
            sent = alerts._load_sent()
            for key in keys:
                sent[key] = time.time()
            alerts._save_sent(sent)
            second = alerts.evaluate(
                health_result=fake_health, send=False)
            self.assertEqual(second["fresh"], [])
            self.assertEqual(len(second["suppressed"]),
                             len(keys))


class TestEngine(TempCase):
    def test_dashboard_shape(self):
        dash = engine.dashboard()
        for area in ("cpu", "memory", "gpu", "storage",
                     "network", "battery",
                     "temperatures", "services",
                     "boot", "errors"):
            self.assertIn(area, dash["areas"])
            self.assertIn(dash["areas"][area]["status"],
                          config.STATUSES)
        self.assertIn(dash["overall"], config.STATUSES)
        self.assertTrue(set(dash["unknown_areas"]) <=
                        set(dash["areas"]))

    def test_monitor_and_intents(self):
        mon = engine.monitor(window=0.2)
        self.assertIsNotNone(
            mon["cpu"]["aggregate_pct"])
        self.assertIn("top_processes", mon)
        high = engine.handle_intent(
            "why is my CPU usage high")
        self.assertEqual(high["intent"], "cpu_high")
        self.assertIn("top_processes", high)
        explained = engine.handle_intent(
            "explain: No space left on device")
        self.assertEqual(explained["intent"], "explain")
        unknown = engine.handle_intent("teleport me")
        self.assertEqual(unknown["intent"], "unknown")

    def test_explain_unknown(self):
        result = engine.explain_error("weird thing 42")
        self.assertIsNone(result["matched"])
        self.assertIn("explanation only",
                      result["note"])


class TestCli(TempCase):
    def _run(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(PKG_LIB)
        return subprocess.run(
            [sys.executable, str(BIN / "dayo-diagnostics"),
             *args], capture_output=True, text=True,
            env=env, timeout=180)

    def test_cli_dashboard_and_guards(self):
        proc = self._run("dashboard")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("areas", data)
        proc = self._run("signal", "1", "TERM")
        self.assertEqual(proc.returncode, 3)
        proc = self._run("signal", "1", "TERM", "--yes")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("PID 1", proc.stderr)

    def test_cli_report_json_redacted_shape(self):
        proc = self._run("report", "--format", "json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("sections_included", data)
        self.assertIn("os", data["sections_included"])

    def test_cli_health(self):
        proc = self._run("health")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("checks", data)
        self.assertIn("unknown_checks", data)


class TestPackaging(unittest.TestCase):
    def test_desktop_install_docs(self):
        apps = PKG_ROOT / "usr/share/applications"
        text = (apps / "dayoos-diagnostics-center.desktop") \
            .read_text()
        self.assertIn("Exec=dayo-diagnostics-center", text)
        self.assertIn("Icon=dayoos-diagnostics-center",
                      text)
        self.assertIn("X-Dayo-Phase=27", text)
        self.assertNotIn("Exec=/usr/bin", text)
        control = (PKG_ROOT / "debian/control").read_text()
        for dep in ("systemd", "pciutils", "usbutils",
                    "lm-sensors"):
            self.assertIn(dep, control)
        for line in (PKG_ROOT / "debian/install") \
                .read_text().splitlines():
            if line.strip():
                self.assertTrue(
                    (PKG_ROOT / line.split()[0]).exists(),
                    line)

    def test_sixteen_docs(self):
        docdir = PKG_ROOT / "usr/share/doc/dayoos-diagnostics"
        expected = [
            "SYSTEM_DIAGNOSTICS_OVERVIEW",
            "SYSTEM_MONITORING", "PROCESS_MANAGER",
            "SERVICE_MANAGER", "LOG_CENTER",
            "BOOT_DIAGNOSTICS", "HARDWARE_DIAGNOSTICS",
            "SENSOR_MONITORING", "CRASH_ANALYSIS",
            "MEMORY_DIAGNOSTICS", "STORAGE_DIAGNOSTICS",
            "NETWORK_DIAGNOSTICS", "HEALTH_CHECK",
            "AI_TROUBLESHOOTING", "DIAGNOSTIC_REPORTS",
            "DIAGNOSTICS_TROUBLESHOOTING"]
        for name in expected:
            path = docdir / f"{name}.md"
            self.assertTrue(path.exists(), name)
            self.assertGreater(len(path.read_text()), 300)

    def test_no_fake_score_or_simulation(self):
        lib = PKG_LIB / "dayo_diag"
        blob = "\n".join(p.read_text()
                         for p in lib.glob("*.py"))
        self.assertNotIn("fake_disk", blob)
        self.assertNotIn("score = 100", blob)
        self.assertNotIn('"score":', blob)
        self.assertIn("unknown", blob.lower())
        self.assertIn("never", blob.lower())


if __name__ == "__main__":
    unittest.main()
