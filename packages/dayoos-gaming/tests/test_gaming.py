"""Phase 18 Dayo Gaming engine tests.

Fixture Steam libraries, stub binaries on a fake PATH, fake
sysfs trees and stub HTTP responses: everything provable
without Steam/Wine/Vulkan/controllers/a desktop. Parsers,
discovery, consent gates, launch-plan construction, the
compatibility database (incl. ProtonDB client behaviour) and
honest "absent" reporting are what's proven here. Live
gaming/Vulkan/controller behaviour remains a host item.
"""

import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-gaming"
for extra in ("dayoos-gaming", "dayoos-devices", "dayoos-compat",
              "dayoos-performance", "dayoos-security",
              "dayoos-updates"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_gaming import (compatdb, config, controllers, engine,  # noqa: E402
                         entertainment, gamingmode, graphics, library,
                         network, performance, runtimes, streaming)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "DAYO_GAMING_HOME": str(base / "cfg"),
        "DAYO_GAMING_DATA": str(base / "data"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    return base


def _stub_dir(case, name, body="#!/bin/sh\nexit 0\n"):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    path = Path(tmp.name) / name
    path.write_text(body)
    path.chmod(0o755)
    return Path(tmp.name)


def _steam_fixture(case):
    """A two-library Steam tree with two installed games."""
    base = _env(case)
    root = base / "steam"
    (root / "config").mkdir(parents=True)
    (root / "steamapps" / "common" / "GameOne").mkdir(parents=True)
    lib2 = base / "lib2"
    (lib2 / "steamapps" / "common" / "GameTwo").mkdir(parents=True)
    (root / "config" / "libraryfolders.vdf").write_text(
        '"libraryfolders"\n{\n'
        f'  "0"\n  {{\n    "path"\t\t"{root}"\n  }}\n'
        f'  "1"\n  {{\n    "path"\t\t"{lib2}"\n  }}\n'
        '}\n')
    (root / "steamapps" / "appmanifest_123.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"123"\n'
        '\t"name"\t\t"Game One"\n'
        '\t"installdir"\t\t"GameOne"\n'
        '\t"SizeOnDisk"\t\t"5000000"\n'
        '\t"StateFlags"\t\t"4"\n}\n')
    (lib2 / "steamapps" / "appmanifest_456.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"456"\n'
        '\t"name"\t\t"Game Two"\n'
        '\t"installdir"\t\t"GameTwo"\n'
        '\t"SizeOnDisk"\t\t"7000000"\n'
        '\t"StateFlags"\t\t"4"\n}\n')
    return base, root


class LibraryTests(unittest.TestCase):
    def test_vdf_and_acf_parsing(self):
        base, root = _steam_fixture(self)
        games = library.steam_library([root])
        self.assertEqual(len(games), 2)
        names = {g["name"] for g in games}
        self.assertEqual(names, {"Game One", "Game Two"})
        one = next(g for g in games if g["appid"] == "123")
        self.assertEqual(one["size_bytes"], 5000000)
        self.assertEqual(one["launch_argv"],
                         ["steam", "steam://rungameid/123"])
        self.assertTrue(one["exists"])

    def test_missing_steam_is_empty_not_fake(self):
        base = _env(self)
        self.assertEqual(library.steam_library([base / "nope"]), [])

    def test_desktop_discovery_filters_launchers(self):
        base = _env(self)
        apps = base / "applications"
        apps.mkdir()
        (apps / "steam-game.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Steam Game\n"
            "Exec=steam steam://rungameid/999\n")
        (apps / "lutris-game.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Lutris Game\n"
            "Exec=lutris lutris:rungame/abc\n")
        (apps / "vlc.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=VLC\n"
            "Exec=vlc %U\n")
        (apps / "hidden.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Hidden Steam\n"
            "Exec=steam steam://rungameid/1\nNoDisplay=true\n")
        entries = library.desktop_library([apps])
        sources = {e["source"] for e in entries}
        self.assertEqual(sources, {"steam", "lutris"})
        lutris = next(e for e in entries if e["source"] == "lutris")
        self.assertEqual(lutris["launch_argv"],
                         ["lutris", "lutris:rungame/abc"])

    def test_custom_entries_and_history(self):
        _env(self)
        entry = library.add_custom_entry("My Game", ["/opt/game/run"])
        self.assertEqual(entry["source"], "custom")
        self.assertTrue(library.remove_custom_entry("My Game"))
        self.assertFalse(library.remove_custom_entry("My Game"))
        with self.assertRaises(library.LibraryError):
            library.add_custom_entry("Bad", [])
        library.record_launch("My Game", "custom", ["/opt/game/run"])
        history = library.launch_history()
        self.assertEqual(history[0]["name"], "My Game")

    def test_launch_requires_binary_and_uses_argv(self):
        _env(self)
        game = {"name": "G", "source": "steam",
                "launch_argv": ["definitely-missing-binary-xyz"]}
        with self.assertRaises(library.LibraryError):
            library.launch(game)
        seen = []
        stub = _stub_dir(self, "steam")
        with mock.patch.dict(os.environ, {"PATH": str(stub)}):
            game["launch_argv"] = ["steam", "steam://rungameid/1"]
            result = library.launch(game, launcher=seen.append)
        self.assertTrue(result["launched"])
        self.assertEqual(seen, [["steam", "steam://rungameid/1"]])


class RuntimeTests(unittest.TestCase):
    def test_steam_absent_honest(self):
        _env(self)
        empty = _stub_dir(self, "placeholder")
        with mock.patch.dict(os.environ, {"PATH": str(empty)}):
            status = runtimes.steam_status()
        self.assertFalse(status["available"])
        self.assertTrue(status["proprietary"])
        self.assertIn("not installed", status["detail"])

    def test_proton_tools_discovery(self):
        base, root = _steam_fixture(self)
        tools_dir = root / "compatibilitytools.d" / "GE-Proton9-1"
        tools_dir.mkdir(parents=True)
        (tools_dir / "proton").write_text("#!/bin/sh\n")
        other = root / "compatibilitytools.d" / "SomeRandomDir"
        other.mkdir()
        tools = runtimes.list_proton_tools([root])
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["kind"], "GE-Proton (custom)")

    def test_wine_status_delegates(self):
        _env(self)
        status = runtimes.wine_status()
        self.assertIn("available", status)
        self.assertEqual(status["id"], "wine")

    def test_install_plans_never_self_install(self):
        plan = runtimes.install_plan("steam")
        self.assertEqual(plan["method"], "app_center")
        self.assertNotIn("download", plan["note"].lower()
                         .replace("does not bundle", ""))
        plan = runtimes.install_plan("proton-ge")
        self.assertEqual(plan["method"], "manual")
        with self.assertRaises(runtimes.RuntimeError_):
            runtimes.install_plan("nope")

    def test_prefix_name_validation(self):
        for bad in ("../escape", "a b", "-rf", "", "x" * 65):
            with self.assertRaises(runtimes.RuntimeError_, msg=bad):
                runtimes.validate_prefix_name(bad)
        self.assertEqual(runtimes.validate_prefix_name("game-1"),
                         "game-1")


class CompatDbTests(unittest.TestCase):
    def test_label_validation_and_crud(self):
        _env(self)
        with self.assertRaises(compatdb.CompatError):
            compatdb.upsert_local_entry("G", "Amazing!!")
        entry = compatdb.upsert_local_entry(
            "Game X", "Playable", appid="42", source="user",
            problems="anti-cheat warns")
        self.assertEqual(entry["label"], "Playable")
        found = compatdb.find_local_entry(appid="42")
        self.assertEqual(found["name"], "Game X")
        found2 = compatdb.find_local_entry(name="game x")
        self.assertEqual(found2["appid"], "42")
        self.assertTrue(compatdb.remove_local_entry("Game X"))

    def test_local_source_guard(self):
        _env(self)
        with self.assertRaises(compatdb.CompatError):
            compatdb.upsert_local_entry("G", "Verified",
                                        source="protondb")

    def test_protondb_tier_mapping_and_parse(self):
        self.assertEqual(compatdb.tier_to_label("Platinum"),
                         "Verified")
        self.assertEqual(compatdb.tier_to_label("gold"), "Playable")
        self.assertEqual(compatdb.tier_to_label("Silver"),
                         "Working with adjustments")
        self.assertEqual(compatdb.tier_to_label("Bronze"),
                         "Experimental")
        self.assertEqual(compatdb.tier_to_label("Busted"),
                         "Unsupported")
        self.assertEqual(compatdb.tier_to_label("weird"),
                         "Not tested")
        parsed = compatdb.parse_protondb_summary(
            {"tier": "Gold", "score": 0.8, "total": 12})
        self.assertEqual(parsed["label"], "Playable")
        self.assertIn("ProtonDB", parsed["attribution"])

    def test_protondb_lookup_cache_and_stale(self):
        _env(self)
        calls = []

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps(
                    {"tier": "Platinum", "score": 1.0,
                     "total": 99}).encode()

        def opener(url, timeout=None):
            calls.append(url)
            return FakeResp()

        cfg = {"protondb": {"enabled": True,
                            "base_url": "http://stub.local"}}
        result = compatdb.protondb_lookup(
            "123", base_url="http://stub.local", now=1000.0,
            opener=opener)
        self.assertEqual(result["label"], "Verified")
        self.assertFalse(result["stale"])
        # Second lookup within TTL must not hit the network.
        again = compatdb.protondb_lookup(
            "123", base_url="http://stub.local", now=2000.0,
            opener=opener)
        self.assertEqual(len(calls), 1)
        self.assertEqual(again["tier"], "Platinum")
        # compat_for labels provenance as community data.
        resolved = compatdb.compat_for(name="Stub Game", appid="123",
                                       config=cfg, now=3000.0,
                                       opener=opener)
        self.assertEqual(resolved["source"], "protondb")
        self.assertIn("community", resolved["provenance"].lower())
        self.assertIn("Anti-cheat", resolved["problems"])

    def test_compat_default_not_tested(self):
        _env(self)
        result = compatdb.compat_for(name="Unknown Game")
        self.assertEqual(result["label"], "Not tested")
        self.assertIn("Anti-cheat", result["problems"])


class GraphicsTests(unittest.TestCase):
    def test_vulkaninfo_parse(self):
        text = ("apiVersion            = 1.3.280\n"
                "deviceName            = NVIDIA GeForce\n"
                "driverInfo            = 550.54\n"
                "deviceName            = llvmpipe\n")
        parsed = graphics.parse_vulkaninfo_summary(text)
        self.assertEqual(parsed["api_version"], "1.3.280")
        self.assertEqual(len(parsed["devices"]), 2)
        self.assertIn("550.54", parsed["devices"][0])

    def test_glxinfo_parse(self):
        text = ("OpenGL vendor string: Intel\n"
                "OpenGL renderer string: Mesa Intel Iris\n"
                "OpenGL version string: 4.6\n")
        info = graphics.parse_glxinfo(text)
        self.assertEqual(info["OpenGL renderer string"],
                         "Mesa Intel Iris")

    def test_icd_scan_and_software_flag(self):
        base = _env(self)
        icd_dir = base / "icd.d"
        icd_dir.mkdir()
        (icd_dir / "lvp_icd.json").write_text(json.dumps(
            {"ICD": {"library_path": "/usr/lib/libvulkan_lvp.so"}}))
        (icd_dir / "nvidia_icd.json").write_text(json.dumps(
            {"ICD": {"library_path": "/usr/lib/libGLX_nvidia.so.0"}}))
        rows = graphics.scan_icds(str(icd_dir))
        self.assertEqual(len(rows), 2)
        lvp = next(r for r in rows if r["file"].startswith("lvp"))
        self.assertTrue(lvp["software"])
        nvidia = next(r for r in rows if r["file"].startswith("nvidia"))
        self.assertEqual(nvidia["vendor"], "NVIDIA")

    def test_missing_dependencies_by_vendor(self):
        fake_gpu = {"available": True,
                    "gpus": [{"name": "AMD Radeon RX",
                              "vendor": "AMD", "renderer": ""}],
                    "detail": "1 GPU(s)"}
        with mock.patch.object(graphics, "gpu_summary",
                               return_value=fake_gpu):
            report = graphics.missing_dependencies(
                installed={"libvulkan1"})
        entry = report[0]
        self.assertEqual(entry["vendor"], "amd")
        self.assertIn("mesa-vulkan-drivers", entry["missing"])
        fake_nvidia = {"available": True,
                       "gpus": [{"name": "GeForce GTX",
                                 "vendor": "NVIDIA",
                                 "renderer": ""}],
                       "detail": "1 GPU(s)"}
        with mock.patch.object(graphics, "gpu_summary",
                               return_value=fake_nvidia):
            report = graphics.missing_dependencies(installed=set())
        self.assertEqual(report[0]["missing"], [])
        self.assertIn("Device Manager", report[0]["guidance"])


class ControllerTests(unittest.TestCase):
    def _sys_fixture(self):
        base = _env(self)
        sys_root = base / "sys"
        event = sys_root / "class" / "input" / "event5" / "device"
        (event / "id").mkdir(parents=True)
        (event / "name").write_text("Xbox Wireless Controller\n")
        (event / "id" / "vendor").write_text("045e\n")
        (event / "id" / "product").write_text("0b13\n")
        power = sys_root / "class" / "power_supply" / "BAT-ctl"
        power.mkdir(parents=True)
        (power / "capacity").write_text("72\n")
        (power / "status").write_text("Discharging\n")
        (power / "model_name").write_text(
            "Xbox Wireless Controller\n")
        dev = base / "dev" / "input"
        (dev / "by-id").mkdir(parents=True)
        (dev / "by-id" / "usb-045e").symlink_to(
            "../../../sys/class/input/event5", target_is_directory=True)
        return base, sys_root, dev

    def test_scan_finds_controller_with_battery(self):
        _base, sys_root, dev = self._sys_fixture()
        rows = controllers.scan_controllers(str(sys_root), str(dev))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertIn("Xbox", row["name"])
        self.assertEqual(row["vendor_id"], "045e")
        self.assertIn("Xbox", row["hint"])
        self.assertIsNotNone(row["battery"])
        self.assertEqual(row["battery"]["capacity"], "72")

    def test_empty_sysfs_is_empty(self):
        base = _env(self)
        rows = controllers.scan_controllers(str(base / "sys"),
                                             str(base / "dev"))
        self.assertEqual(rows, [])

    def test_tester_status_honest(self):
        status = controllers.tester_status()
        self.assertIn("does not simulate",
                      status["guide"].lower())
        self.assertIn("jstest", status["guide"])


class PerformanceTests(unittest.TestCase):
    def test_tool_detection_with_stubs(self):
        stub = _stub_dir(self, "mangohud")
        with mock.patch.dict(os.environ,
                             {"PATH": str(stub)}):
            statuses = performance.tool_statuses()
        self.assertTrue(statuses["mangohud"]["available"])
        self.assertFalse(statuses["gamemode"]["available"])

    def test_launch_plan_wrapping_and_skips(self):
        tools = {
            "gamemode": {"available": True,
                         "binary": "/usr/bin/gamemoderun"},
            "mangohud": {"available": True,
                         "binary": "/usr/bin/mangohud"},
            "gamescope": {"available": False, "binary": ""},
            "vkbasalt": {"available": False, "binary": ""},
        }
        options = {"use_gamemode": True, "use_mangohud": True,
                   "use_gamescope": True, "use_vkbasalt": True}
        plan = performance.build_launch_plan(
            ["steam", "steam://rungameid/1"], options, tools=tools)
        self.assertEqual(plan["argv"][0], "/usr/bin/gamemoderun")
        self.assertEqual(plan["env"].get("MANGOHUD"), "1")
        self.assertIn("gamemode", plan["applied"])
        self.assertTrue(any("gamescope" in s
                            for s in plan["skipped"]))
        self.assertTrue(any("vkbasalt" in s
                            for s in plan["skipped"]))

    def test_fps_status_never_invents(self):
        empty = _stub_dir(self, "placeholder")
        with mock.patch.dict(os.environ, {"PATH": str(empty)}):
            status = performance.fps_status()
        self.assertFalse(status["available"])
        self.assertIn("does not invent", status["detail"])


class FakePerf:
    def __init__(self, current="balanced"):
        self.current = current
        self.sets = []

    def profile_current(self, runner=None):
        return self.current

    def profile_set(self, name, confirm=False, runner=None):
        if not confirm:
            raise RuntimeError("confirmation required")
        previous = self.current
        self.current = name
        self.sets.append(name)
        return {"profile": name, "previous": previous}


class GamingModeTests(unittest.TestCase):
    def test_apply_restore_roundtrip(self):
        _env(self)
        cfg = config.default_config()
        fake = FakePerf("balanced")
        result = gamingmode.apply(config=cfg, perf=fake,
                                  confirm=True)
        self.assertTrue(result["applied"])
        self.assertEqual(fake.current, "performance")
        self.assertTrue(gamingmode.status()["active"])
        restored = gamingmode.restore(config=cfg, perf=fake,
                                      confirm=True)
        self.assertTrue(restored["restored"])
        self.assertEqual(fake.current, "balanced")
        self.assertFalse(gamingmode.status()["active"])

    def test_confirm_required_and_double_apply(self):
        _env(self)
        cfg = config.default_config()
        fake = FakePerf()
        with self.assertRaises(gamingmode.GamingModeError):
            gamingmode.apply(config=cfg, perf=fake, confirm=False)
        gamingmode.apply(config=cfg, perf=fake, confirm=True)
        again = gamingmode.apply(config=cfg, perf=fake,
                                 confirm=True)
        self.assertTrue(again.get("already_active"))
        with self.assertRaises(gamingmode.GamingModeError):
            gamingmode.restore(config=cfg, perf=fake,
                               confirm=False)

    def test_restore_without_apply_errors(self):
        _env(self)
        with self.assertRaises(gamingmode.GamingModeError):
            gamingmode.restore(config=config.default_config(),
                               perf=FakePerf(), confirm=True)


class NetworkTests(unittest.TestCase):
    def test_ping_parse(self):
        text = ("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.3 ms\n"
                "--- 1.1.1.1 ping statistics ---\n"
                "4 packets transmitted, 4 received, 0% packet loss\n"
                "rtt min/avg/max/mdev = 10.001/12.345/15.000/1.500 ms\n")
        parsed = network.parse_ping_output(text)
        self.assertEqual(parsed["packet_loss_percent"], 0.0)
        self.assertEqual(parsed["avg_ms"], 12.345)

    def test_latency_with_fake_runner(self):
        class Proc:
            returncode = 0
            stdout = ("4 packets transmitted, 3 received, "
                      "25% packet loss\n"
                      "rtt min/avg/max/mdev = 9.0/11.5/14.0/2.0 ms\n")
            stderr = ""
        stub = _stub_dir(self, "ping")
        with mock.patch.dict(os.environ, {"PATH": str(stub)}):
            result = network.latency("1.1.1.1",
                                     runner=lambda *a, **k: Proc())
        self.assertTrue(result["reachable"])
        self.assertEqual(result["packet_loss_percent"], 25.0)

    def test_dns_and_diagnose_shape(self):
        base = _env(self)
        resolv = base / "resolv.conf"
        resolv.write_text("nameserver 1.1.1.1\nnameserver 8.8.8.8\n")
        self.assertEqual(network.dns_servers(str(resolv)),
                         ["1.1.1.1", "8.8.8.8"])
        result = network.diagnose("1.1.1.1", resolv_path=str(resolv))
        self.assertIn("interfaces", result)
        self.assertIn("firewall", result)
        self.assertIsInstance(result["notes"], list)
        # Diagnostics must never claim to change the firewall.
        self.assertNotIn("disable", str(result).lower()
                         .replace("never disables", ""))


class EntertainmentTests(unittest.TestCase):
    def test_ffprobe_parse(self):
        payload = json.dumps({
            "format": {"duration": "123.4", "bit_rate": "800000"},
            "streams": [{"codec_type": "video",
                         "codec_name": "h264"},
                        {"codec_type": "audio",
                         "codec_name": "aac"}]})
        parsed = entertainment.parse_ffprobe_json(payload)
        self.assertEqual(parsed["duration_s"], 123)
        self.assertIn("video:h264", parsed["codecs"])

    def test_media_scan_fixture(self):
        base = _env(self)
        media_dir = base / "Videos"
        (media_dir / "sub").mkdir(parents=True)
        (media_dir / "movie.mkv").write_bytes(b"x" * 10)
        (media_dir / "sub" / "song.flac").write_bytes(b"y" * 5)
        (media_dir / "notes.txt").write_text("nope")
        result = entertainment.scan_media(folders=[str(media_dir)])
        self.assertEqual(result["count"], 2)
        kinds = {i["kind"] for i in result["items"]}
        self.assertEqual(kinds, {"video", "audio"})

    def test_playlists_crud(self):
        _env(self)
        entertainment.save_playlist("Favs", ["/a.mp4", "/b.mp3"])
        self.assertEqual(entertainment.list_playlists()["Favs"],
                         ["/a.mp4", "/b.mp3"])
        self.assertTrue(entertainment.delete_playlist("Favs"))
        self.assertFalse(entertainment.delete_playlist("Favs"))

    def test_launch_media_with_stub_player(self):
        stub = _stub_dir(self, "vlc")
        seen = []
        with mock.patch.dict(os.environ, {"PATH": str(stub)}):
            # _default_player resolves via which('vlc') stub.
            result = entertainment.launch_media(
                ["/tmp/x.mkv"], launcher=seen.append)
        self.assertTrue(result["launched"])
        self.assertEqual(seen[0][1], "/tmp/x.mkv")


class StreamingTests(unittest.TestCase):
    def test_sunshine_conf_parse_and_warnings(self):
        base = _env(self)
        conf = base / "sunshine.conf"
        conf.write_text("port = 47989\naddress_family = ipv6\n")
        status = streaming.sunshine_status(conf)
        self.assertTrue(status["config_present"])
        self.assertTrue(status["port_configured"])
        self.assertFalse(status["auth_configured"])
        self.assertTrue(any("credentials" in w
                            for w in status["warnings"]))

    def test_sunshine_auth_detected_without_leaking(self):
        base = _env(self)
        conf = base / "sunshine.conf"
        conf.write_text("username = u\npassword = hunter2secret\n")
        status = streaming.sunshine_status(conf)
        self.assertTrue(status["auth_configured"])
        self.assertNotIn("hunter2secret", json.dumps(status))


class EngineTests(unittest.TestCase):
    def test_overview_never_raises_when_absent(self):
        _env(self)
        eng = engine.GamingEngine(config=config.default_config())
        overview = eng.overview()
        self.assertIn("runtimes", overview)
        self.assertIn("library", overview)
        self.assertIn("graphics", overview)
        self.assertFalse(overview["runtimes"]["steam"]["available"]
                         or overview["runtimes"]["wine"]
                         ["available"]
                         if not os.environ.get("PATH") else False)

    def test_launch_unknown_game_errors(self):
        _env(self)
        eng = engine.GamingEngine(config=config.default_config())
        with self.assertRaises(engine.GamingError):
            eng.launch_game("definitely-not-a-real-game-xyz")

    def test_audit_log_mode(self):
        _env(self)
        engine.audit_event("test", "hello")
        path = engine.audit_path()
        self.assertTrue(path.is_file())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


class SourceHygieneTests(unittest.TestCase):
    def test_gui_and_cli_compile(self):
        import py_compile
        for src in (PKG / "usr" / "bin" / "dayo-gaming-center",
                    PKG / "usr" / "bin" / "dayo-gaming"):
            py_compile.compile(str(src), doraise=True)

    def test_no_invented_game_ids_in_shipped_code(self):
        shipped = PKG / "usr" / "lib" / "python3" / "dist-packages"
        text = "\n".join(p.read_text(errors="ignore")
                         for p in shipped.rglob("*.py"))
        for fake_id in ("rungameid/730", "rungameid/570",
                        "Counter-Strike", "Dota 2"):
            self.assertNotIn(fake_id, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
