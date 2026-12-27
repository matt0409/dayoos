"""Phase 13 Dayo Performance Center engine tests.

Parsers are tested against synthetic /proc and /sys trees; actions are
tested with fake command runners (no real systemctl/pkexec/apt calls).
The sandbox has no battery/GPU/hwmon/cpufreq hardware, which is
exactly why fixtures are needed — and why the engine must degrade to
honest "unavailable" values instead of inventing metrics.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "dayoos-performance"
                       / "usr" / "lib" / "python3" / "dist-packages"))

from dayo_perf import engine as perf  # noqa: E402


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def fake_runner_factory(table=None, default=(0, "", "")):
    """Return _run stand-in recording calls; table maps argv-tuple->rc/out/err
    or a callable(args)->(rc,out,err)."""
    calls = []

    def fake(args, timeout=25):
        calls.append(list(args))
        if table:
            key = tuple(args)
            if key in table:
                return table[key](args) if callable(table[key]) \
                    else table[key]
            for prefix, value in table.items():
                if isinstance(prefix, str) and " ".join(args).startswith(prefix):
                    return value(args) if callable(value) else value
        return default

    fake.calls = calls
    return fake


STAT_A = "cpu  100 0 100 800 50 0 0 0 0 0\ncpu0 50 0 50 400 25 0 0 0 0 0\n"
STAT_B = "cpu  150 0 150 900 50 0 0 0 0 0\ncpu0 75 0 75 450 25 0 0 0 0 0\n"

MEMINFO = """MemTotal:       16384000 kB
MemFree:         1024000 kB
MemAvailable:    8192000 kB
Buffers:          512000 kB
Cached:          4096000 kB
Shmem:               512 kB
SReclaimable:     256000 kB
SwapTotal:       4096000 kB
SwapFree:        3072000 kB
"""

DISKSTATS_A = "   8       0 sda 100 0 8000 10 50 0 800 5 0 20 0\n" \
              "   7       0 loop0 5 0 40 0 0 0 0 0 0 0 0\n"
DISKSTATS_B = "   8       0 sda 100 0 16000 10 50 0 2400 5 0 520 0\n" \
              "   7       0 loop0 5 0 40 0 0 0 0 0 0 0 0\n"

NETDEV_A = "Inter-|   Receive        |  Transmit\n" \
           " face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n" \
           "    lo: 1000 10 0 0 0 0 0 0 1000 10 0 0 0 0 0 0\n" \
           "  eth0: 10000 10 0 0 0 0 0 0 20000 10 0 0 0 0 0 0\n"
NETDEV_B = "    lo: 1000 10 0 0 0 0 0 0 1000 10 0 0 0 0 0 0\n" \
           "  eth0: 11000 10 0 0 0 0 0 0 23000 10 0 0 0 0 0 0\n"


class ParserTests(unittest.TestCase):
    def test_meminfo(self):
        mem = perf.parse_meminfo(MEMINFO)
        self.assertEqual(mem["total_bytes"], 16384000 * 1024)
        self.assertEqual(mem["available_bytes"], 8192000 * 1024)
        self.assertEqual(mem["swap_used_bytes"], 1024000 * 1024)
        self.assertAlmostEqual(mem["used_pct"], 50.0, places=1)
        self.assertAlmostEqual(mem["swap_used_pct"], 25.0, places=1)

    def test_cpu_percent(self):
        prev = perf.parse_cpu_stat(STAT_A)
        curr = perf.parse_cpu_stat(STAT_B)
        # total +200, idle +100 -> 50% busy
        self.assertAlmostEqual(perf.cpu_percent(prev, curr), 50.0, places=1)
        self.assertEqual(perf.cpu_percent(prev, prev), 0.0)

    def test_loadavg_and_pressure(self):
        load = perf.parse_loadavg("0.42 0.30 0.21 2/300 999\n")
        self.assertAlmostEqual(load["load1"], 0.42)
        pressure = perf.parse_pressure(
            "some avg10=12.50 avg60=3.00 avg300=1.00 total=100\n"
            "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n")
        self.assertAlmostEqual(pressure["some"]["avg10"], 12.5)
        self.assertEqual(pressure["full"]["total"], 0.0)

    def test_disk_rates_and_skip(self):
        prev = perf.parse_diskstats(DISKSTATS_A)
        curr = perf.parse_diskstats(DISKSTATS_B)
        rates = perf.disk_rates(prev, curr, 1.0)
        self.assertNotIn("loop0", rates)
        # 8000 sectors read in 1 s = 8000*512 B/s; io ticks +500ms = 50%
        self.assertEqual(rates["sda"]["read_bps"], 8000 * 512)
        self.assertEqual(rates["sda"]["write_bps"], 1600 * 512)
        self.assertAlmostEqual(rates["sda"]["busy_pct"], 50.0, places=1)

    def test_net_rates(self):
        prev = perf.parse_netdev(NETDEV_A)
        curr = perf.parse_netdev(NETDEV_B)
        rates = perf.net_rates(prev, curr, 2.0)
        self.assertEqual(rates["eth0"]["rx_bps"], 500.0)
        self.assertEqual(rates["eth0"]["tx_bps"], 1500.0)
        self.assertEqual(rates["lo"]["rx_bps"], 0.0)

    def test_process_stat_parse(self):
        # comm with parens/spaces must survive: (my (app))
        text = "123 (my (app)) S 1 123 123 0 -1 4194304 100 0 0 0 " \
               "200 50 0 0 20 0 1 0 4567 10000000 500\n"
        proc = perf.parse_process_stat(text)
        self.assertEqual(proc["pid"], 123)
        self.assertEqual(proc["name"], "my (app)")
        self.assertEqual(proc["cpu_ticks"], 250)
        self.assertEqual(proc["rss_pages"], 500)


class FakeProcSysTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-perf-test-"))
        self.proc = self.tmp / "proc"
        self.sys = self.tmp / "sys"
        write(self.proc / "stat", STAT_A)
        write(self.proc / "meminfo", MEMINFO)
        write(self.proc / "diskstats", DISKSTATS_A)
        write(self.proc / "net" / "dev", NETDEV_A)
        write(self.proc / "loadavg", "0.10 0.20 0.30 1/100 1\n")
        write(self.proc / "uptime", "3600.5 100.0\n")
        write(self.proc / "pressure" / "memory",
              "some avg10=25.00 avg60=10.00 avg300=5.00 total=999\n")
        write(self.proc / "sys" / "vm" / "swappiness", "60\n")
        for pid, name, ticks, rss_kb in ((123, "busyapp", 500, 200000),
                                        (124, "idleapp", 10, 5000)):
            write(self.proc / str(pid) / "stat",
                  f"{pid} ({name}) R 1 1 1 0 -1 0 0 0 0 0 "
                  f"{ticks} 0 0 0 20 0 1 0 100 1000000 {rss_kb // 4}\n")
            write(self.proc / str(pid) / "status",
                  f"Name:\t{name}\nVmRSS:\t{rss_kb} kB\n")
            write(self.proc / str(pid) / "cmdline",
                  f"/usr/bin/{name}\x00--flag\x00")
        # sysfs
        pol = self.sys / "devices/system/cpu/cpufreq/policy0"
        write(pol / "scaling_cur_freq", "2000000\n")
        write(pol / "cpuinfo_max_freq", "4000000\n")
        write(pol / "scaling_governor", "powersave\n")
        write(pol / "scaling_driver", "intel_pstate\n")
        hw = self.sys / "class/hwmon/hwmon0"
        write(hw / "name", "coretemp\n")
        write(hw / "temp1_input", "65000\n")
        write(hw / "temp1_label", "Package id 0\n")
        zone = self.sys / "class/thermal/thermal_zone0"
        write(zone / "type", "x86_pkg_temp\n")
        write(zone / "temp", "45000\n")
        bat = self.sys / "class/power_supply/BAT0"
        write(bat / "type", "Battery\n")
        write(bat / "capacity", "42\n")
        write(bat / "status", "Discharging\n")
        write(bat / "energy_now", "24000000\n")
        write(bat / "energy_full", "30000000\n")
        write(bat / "power_now", "12000000\n")
        write(bat / "cycle_count", "310\n")
        write(bat / "present", "1\n")
        ac = self.sys / "class/power_supply/AC0"
        write(ac / "type", "Mains\n")
        write(ac / "online", "0\n")
        dev = self.sys / "class/drm/card0/device"
        write(dev / "vendor", "0x8086\n")
        write(dev / "device", "0x9a49\n")
        write(dev / "uevent", "DRIVER=i915\n")
        write(dev / "mem_info_vram_total", "17179869184\n")
        write(dev / "mem_info_vram_used", "1073741824\n")

    def test_processes_snapshot_and_rates(self):
        snap = perf.snapshot(self.proc)
        self.assertEqual(snap["process_count"], 2)
        self.assertEqual(snap["processes"][123]["rss_bytes"], 200000 * 1024)
        self.assertEqual(snap["processes"][123]["command"], "/usr/bin/busyapp")
        curr_procs = {pid: dict(p) for pid, p in snap["processes"].items()}
        curr_procs[123]["cpu_ticks"] += 100  # +1s CPU over 1s at 100Hz
        rates = perf.process_rates(snap["processes"], curr_procs, 1.0,
                                   clk_tck=100)
        self.assertEqual(rates[0]["name"], "busyapp")
        self.assertAlmostEqual(rates[0]["cpu_pct"], 100.0, places=1)

    def test_cpu_freq_temps_battery_gpu(self):
        freq = perf.cpu_freq_info(self.sys)
        self.assertEqual(freq["policies"][0]["governor"], "powersave")
        self.assertAlmostEqual(freq["current_mhz_avg"], 2000.0)
        temps = perf.temps_info(self.sys)
        by_source = {t["source"]: t["celsius"] for t in temps}
        self.assertEqual(by_source["coretemp"], 65.0)
        self.assertEqual(by_source["x86_pkg_temp"], 45.0)
        bat = perf.battery_info(self.sys)
        self.assertFalse(bat["on_ac"])
        entry = bat["batteries"][0]
        self.assertEqual(entry["capacity_pct"], 42)
        self.assertAlmostEqual(entry["health_pct"], 80.0, places=1)
        self.assertEqual(entry["minutes_to_empty"], 120)
        self.assertEqual(entry["cycle_count"], 310)
        gpus = perf.gpu_info(self.sys,
                             runner=fake_runner_factory({":": (1, "", "")}))
        self.assertEqual(gpus[0]["vendor"], "intel")
        self.assertEqual(gpus[0]["driver"], "i915")
        self.assertEqual(gpus[0]["vram_total_bytes"], 17179869184)
        self.assertIsNone(gpus[0]["busy_pct"])  # intel file absent -> None

    def test_pressure_and_swappiness(self):
        pressure = perf.pressure_info(self.proc)
        self.assertAlmostEqual(pressure["memory"]["some"]["avg10"], 25.0)
        self.assertIsNone(pressure["cpu"])
        self.assertEqual(perf.swappiness_value(self.proc), 60)

    def test_recommended_profile(self):
        bat = perf.battery_info(self.sys)
        # health exactly 80, discharging -> balanced (never performance)
        self.assertEqual(perf.recommended_profile(bat), "balanced")
        worn = {"on_ac": False,
                "batteries": [{"health_pct": 65.0}]}
        self.assertEqual(perf.recommended_profile(worn), "power-saver")
        self.assertEqual(perf.recommended_profile(
            {"on_ac": True, "batteries": []}), "balanced")

    def test_overview_with_fake_roots(self):
        with mock.patch.dict(os.environ,
                             {"DAYO_PERF_PROC_ROOT": str(self.proc),
                              "DAYO_PERF_SYS_ROOT": str(self.sys)}), \
             mock.patch.object(perf, "_devices", return_value=None), \
             mock.patch.object(perf, "_which", return_value=None):
            ov = perf.overview()
        self.assertEqual(ov["memory"]["total_bytes"], 16384000 * 1024)
        self.assertEqual(len(ov["gpus"]), 1)
        self.assertEqual(ov["profile"], None)


class BootAnalysisTests(unittest.TestCase):
    def test_parse_time_and_blame(self):
        def runner(args, timeout=25):
            if args[1] == "time":
                return 0, ("Startup finished in 2.5s (kernel) + 8.0s "
                           "(userspace) = 10.5s\n"
                           "graphical.target reached after 8.0s\n"), ""
            return 0, " 5.200s NetworkManager.service\n 1.100s sddm.service\n", ""

        with mock.patch.object(perf, "_which", return_value="/usr/bin/x"):
            boot = perf.boot_analysis(runner)
        self.assertTrue(boot["available"])
        self.assertEqual(boot["slowest_services"][0]["service"],
                         "NetworkManager.service")
        self.assertAlmostEqual(boot["slowest_services"][0]["seconds"], 5.2)
        self.assertEqual(boot["times_seconds"]["graphical.target reached"],
                         8.0)

    def test_unavailable_paths(self):
        with mock.patch.object(perf, "_which", return_value=None):
            boot = perf.boot_analysis(fake_runner_factory())
        self.assertFalse(boot["available"])
        with mock.patch.object(perf, "_which", return_value="/usr/bin/x"):
            boot2 = perf.boot_analysis(
                lambda a, timeout=25: (1, "", "Failed to connect to bus"))
        self.assertFalse(boot2["available"])
        self.assertIn("Failed to connect", boot2["reason"])


class DiagnosticsTests(unittest.TestCase):
    def _base_ov(self):
        return {"memory": {"used_pct": 40.0, "swap_used_pct": 0.0},
                "pressure": {"memory": None},
                "cpu_freq": {}, "temperatures": [], "gpus": [],
                "battery": {"batteries": []}}

    def test_memory_pressure_rule(self):
        ov = self._base_ov()
        ov["pressure"] = {"memory": {"some": {"avg10": 35.0}}}
        titles = [f["title"] for f in perf.diagnose(ov)]
        self.assertIn("Memory pressure detected", titles)

    def test_thermal_and_battery_rules(self):
        ov = self._base_ov()
        ov["temperatures"] = [{"source": "coretemp", "label": "Core 0",
                               "celsius": 108.0}]
        ov["battery"] = {"batteries": [{"name": "BAT0", "health_pct": 72.0}]}
        findings = perf.diagnose(ov)
        severities = {f["severity"] for f in findings}
        self.assertIn("critical", severities)
        self.assertTrue(any("Battery health" in f["title"]
                            for f in findings))

    def test_throttle_and_software_rendering(self):
        ov = self._base_ov()
        ov["cpu_freq"] = {"current_mhz_avg": 900.0, "max_mhz": 4000.0}
        ov["gpus"] = [{"vendor": "intel",
                       "renderers": {"renderer": "llvmpipe (LLVM 17)"}}]
        rates = {"cpu_pct": 80.0, "processes": [], "disks": {}}
        titles = [f["title"] for f in perf.diagnose(ov, rates=rates)]
        self.assertIn("Possible thermal throttling", titles)
        self.assertIn("Hardware acceleration appears inactive", titles)

    def test_slow_boot_service_rule(self):
        ov = self._base_ov()
        boot = {"available": True, "times_seconds": {},
                "slowest_services": [{"service": "flatpak-system-helper.service",
                                      "seconds": 6.5}]}
        findings = perf.diagnose(ov, boot=boot)
        self.assertTrue(any("Slow boot service" in f["title"]
                            for f in findings))

    def test_clean_snapshot_no_findings(self):
        self.assertEqual(perf.diagnose(self._base_ov()), [])


class CatalogAndSafetyTests(unittest.TestCase):
    def test_catalog_complete(self):
        ids = [o["id"] for o in perf.OPTIMIZATIONS]
        self.assertEqual(len(ids), len(set(ids)))
        for opt in perf.OPTIMIZATIONS:
            for key in ("title", "category", "what", "why", "risk",
                        "impact"):
                self.assertTrue(opt[key].strip(),
                                f"{opt['id']} missing {key}")
            self.assertIn("reversible", opt)
            self.assertIn("applyable", opt)
        swim = perf.optimization_by_id("swappiness-review")
        self.assertFalse(swim["applyable"])

    def test_protected_services(self):
        for unit in ("NetworkManager.service", "sddm.service",
                     "systemd-journald.service", "polkit.service",
                     "dayoos-backup.timer", "dbus.service",
                     "accounts-daemon.service"):
            self.assertTrue(perf.is_protected(unit), unit)
        for unit in ("cups.service", "avahi-daemon.service",
                     "bluetooth.service"):
            self.assertFalse(perf.is_protected(unit), unit)

    def test_service_disable_refuses_protected_and_unconfirmed(self):
        runner = fake_runner_factory()
        with self.assertRaises(perf.ProtectedError):
            perf.set_service_enabled("NetworkManager.service", False,
                                     confirm=True, runner=runner)
        with self.assertRaises(perf.ConfirmationRequired):
            perf.set_service_enabled("cups.service", False, confirm=False,
                                     runner=runner)
        self.assertEqual(runner.calls, [])  # nothing executed
        with self.assertRaises(perf.PerfError):
            perf.set_service_enabled("x; rm -rf /", False, confirm=True,
                                     runner=runner)

    def test_user_service_disable_via_runner(self):
        runner = fake_runner_factory()
        result = perf.set_service_enabled("myapp.service", False,
                                          scope="user", confirm=True,
                                          runner=runner)
        self.assertFalse(result["enabled"])
        self.assertIn("--user", runner.calls[0])


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-perf-home-"))
        (self.tmp / ".config" / "dayoos").mkdir(parents=True)
        patcher = mock.patch.object(perf, "config_home",
                                    return_value=self.tmp / ".config")
        patcher.start()
        self.addCleanup(patcher.stop)
        cache_patcher = mock.patch.object(
            perf, "cache_home", return_value=self.tmp / ".cache")
        cache_patcher.start()
        self.addCleanup(cache_patcher.stop)

    def test_power_profile_apply_revert(self):
        state = {"profile": "balanced"}

        def runner(args, timeout=25):
            if args[:2] == ["powerprofilesctl", "get"]:
                return 0, state["profile"] + "\n", ""
            if args[:2] == ["powerprofilesctl", "set"]:
                state["profile"] = args[2]
                return 0, "", ""
            return 1, "", "unexpected"

        with mock.patch.object(perf, "_which", return_value="/usr/bin/x"):
            out = perf.apply_optimization("power-profile",
                                          {"profile": "power-saver"},
                                          confirm=True, runner=runner)
            self.assertEqual(state["profile"], "power-saver")
            self.assertEqual(out["previous"], "balanced")
            self.assertIn("power-profile",
                          perf.applied_optimizations())
            perf.revert_optimization("power-profile", confirm=True,
                                     runner=runner)
            self.assertEqual(state["profile"], "balanced")
            self.assertNotIn("power-profile",
                             perf.applied_optimizations())

    def test_power_profile_requires_confirm(self):
        with self.assertRaises(perf.ConfirmationRequired):
            perf.apply_optimization("power-profile", {"profile": "x"},
                                    confirm=False,
                                    runner=fake_runner_factory())

    def test_thumbnail_clean_and_revert_record(self):
        thumb = self.tmp / ".cache" / "thumbnails" / "normal"
        write(thumb / "a.png", "x" * 100)
        result = perf.apply_optimization("thumbnail-clean", {},
                                         confirm=True)
        self.assertEqual(result["freed_bytes"], 100)
        self.assertFalse((thumb / "a.png").exists())
        revert = perf.revert_optimization("thumbnail-clean", confirm=True)
        self.assertTrue(revert["reverted"])
        self.assertIn("nothing to restore", revert["note"])

    def test_kwin_effects_apply_revert(self):
        runner = fake_runner_factory()
        with mock.patch.object(perf, "_which", return_value="/usr/bin/gdbus"):
            out = perf.apply_optimization("kwin-reduce-effects", {},
                                          confirm=True, runner=runner)
        self.assertEqual(out["unloaded"], ["blur", "slidingpopups"])
        verbs = [" ".join(c) for c in runner.calls]
        self.assertTrue(all("unloadEffect" in v for v in verbs))
        runner2 = fake_runner_factory()
        with mock.patch.object(perf, "_which", return_value="/usr/bin/gdbus"):
            perf.revert_optimization("kwin-reduce-effects", confirm=True,
                                     runner=runner2)
        self.assertTrue(all("loadEffect" in " ".join(c)
                            for c in runner2.calls))

    def test_swappiness_review_not_applyable(self):
        with self.assertRaises(perf.PerfError):
            perf.apply_optimization("swappiness-review", {}, confirm=True)

    def test_startup_disable_enable_roundtrip(self):
        autostart = self.tmp / ".config" / "autostart"
        write(autostart / "myapp.desktop",
              "[Desktop Entry]\nName=My App\nExec=myapp\n"
              "Comment=demo\nX-GNOME-Autostart-enabled=true\n")
        apps = {a["id"]: a for a in perf.list_startup_apps()}
        self.assertTrue(apps["myapp.desktop"]["enabled"])
        with self.assertRaises(perf.ConfirmationRequired):
            perf.set_startup_enabled("myapp.desktop", False, confirm=False)
        perf.set_startup_enabled("myapp.desktop", False, confirm=True)
        text = (autostart / "myapp.desktop").read_text()
        self.assertIn("Hidden=true", text)
        self.assertIn("Exec=myapp", text)  # original content preserved
        apps2 = {a["id"]: a for a in perf.list_startup_apps()}
        self.assertFalse(apps2["myapp.desktop"]["enabled"])
        perf.set_startup_enabled("myapp.desktop", True, confirm=True)
        text = (autostart / "myapp.desktop").read_text()
        self.assertIn("Hidden=false", text)


class BenchmarkTests(unittest.TestCase):
    def test_storage_bench(self):
        data = perf.bench_storage(size_mb=2)
        self.assertGreater(data["write_mib_s"], 0)
        self.assertGreater(data["read_mib_s"], 0)

    def test_app_startup_bench(self):
        data = perf.bench_app_startup(["/usr/bin/true"], runs=2)
        self.assertGreater(data["median_ms"], 0)
        with self.assertRaises(perf.PerfError):
            perf.bench_app_startup(["/nonexistent/binary-xyz"], runs=1)

    def test_compare_math(self):
        before = {"idle": {"cpu_pct": 10.0, "memory_used_bytes": 1000},
                  "app_startup": {"median_ms": 100.0},
                  "storage_tmp": {"write_mib_s": 100.0, "read_mib_s": 200.0},
                  "boot": {"available": True,
                           "times_seconds": {"Total time": 20.0}}}
        after = {"idle": {"cpu_pct": 5.0, "memory_used_bytes": 800},
                 "app_startup": {"median_ms": 80.0},
                 "storage_tmp": {"write_mib_s": 125.0, "read_mib_s": 200.0},
                 "boot": {"available": True,
                          "times_seconds": {"Total time": 16.0}}}
        report = perf.compare_benchmarks(before, after)
        self.assertAlmostEqual(report["idle_cpu_pct"]["delta_pct"], -50.0)
        self.assertAlmostEqual(report["app_startup_ms"]["delta_pct"], -20.0)
        self.assertAlmostEqual(report["storage_write_mib_s"]["delta_pct"],
                               25.0)
        self.assertAlmostEqual(report["boot_total_s"]["delta_pct"], -20.0)


class CliSmokeTests(unittest.TestCase):
    def test_cli_overview_show_and_refusal(self):
        import subprocess
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "packages" / "dayoos-performance"
                                / "usr" / "lib" / "python3" / "dist-packages")
        cli = str(ROOT / "packages" / "dayoos-performance" / "usr" / "bin"
                  / "dayo-perf")
        show = subprocess.run([sys.executable, cli, "optimize", "show",
                               "swappiness-review"],
                              capture_output=True, text=True, env=env)
        self.assertEqual(show.returncode, 0, show.stderr)
        self.assertIn("Risk:", show.stdout)
        refuse = subprocess.run([sys.executable, cli, "optimize", "apply",
                                 "power-profile", "--param",
                                 "profile=balanced"],
                                capture_output=True, text=True, env=env)
        self.assertEqual(refuse.returncode, 1)
        self.assertIn("Nothing was changed", refuse.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
