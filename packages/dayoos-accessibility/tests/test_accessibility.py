"""Phase 23 Dayo Accessibility tests.

Settings apply to real temp KDE config files with
read-back verification; command tools (kwriteconfig6,
Orca, speech engines, whisper, pactl, OSK injectors) are
driven through recording fake runners or stub binaries on
PATH — argv construction, persistence, privacy deletions,
and honest failure reporting are all asserted. Live
Plasma/Orca/hardware behaviour remains NOT TESTED (no such
environment in the sandbox) and is labelled so in docs.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-accessibility"
for extra in ("dayoos-accessibility", "dayoos-ai"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_access import (audit, config as access_config,  # noqa: E402
                         dictation, engine, hearing,
                         kdeconfig, osk, profiles,
                         screenreader, settings, speech)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    home = base / "home"
    (home / ".config").mkdir(parents=True)
    (home / ".config" / "kdeglobals").write_text(
        "[General]\n"
        "font=Noto Sans,10,-1,5,50,0,0,0,0,0\n"
        "menuFont=Noto Sans,10,-1,5,50,0,0,0,0,0\n"
        "smallestReadableFont=Noto Sans,8,-1,5,50,0,0,0,0,0\n")
    patcher = mock.patch.dict(os.environ, {
        "HOME": str(home),
        "DAYO_ACCESS_HOME": str(base / "conf"),
        "DAYO_ACCESS_DATA": str(base / "data"),
        "XDG_CONFIG_HOME": str(base / "xdg"),
        "XDG_DATA_HOME": str(base / "xdgdata"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    return base


def _kde(home):
    return home / ".config" if False else None


def _read(path_home, filename, group, key):
    return kdeconfig.read_value(filename, group, key,
                                config_home=str(path_home))


class SettingsApplyTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.home = self.base / "home"
        self.kde = str(self.home / ".config")

    def test_defaults_stock(self):
        state = access_config.load_state()
        self.assertEqual(state["settings"]["text_scale"], 1.0)
        self.assertFalse(state["settings"]["high_contrast"])
        self.assertFalse(state["screen_reader_autostart"])

    def test_text_scale_writes_kdeglobals_verified(self):
        result = settings.apply_setting(
            "text_scale", 1.5, config_home=self.kde)
        self.assertTrue(result["applied"])
        self.assertTrue(result["verified"])
        font = _read(self.kde, "kdeglobals", "General",
                     "font")
        self.assertIn(",15,", font)
        smallest = _read(self.kde, "kdeglobals", "General",
                         "smallestReadableFont")
        self.assertIn(",12,", smallest)

    def test_text_scale_idempotent_not_compounding(self):
        settings.apply_setting("text_scale", 1.5,
                               config_home=self.kde)
        settings.apply_setting("text_scale", 1.25,
                               config_home=self.kde)
        font = _read(self.kde, "kdeglobals", "General",
                     "font")
        # 10 * 1.25 = 12.5 -> rounds to 12 or 13, NOT 10*1.5*1.25
        size = float(font.split(",")[1])
        self.assertEqual(size, 12.5)  # 10*1.25 exactly

    def test_cursor_and_doubleclick(self):
        r1 = settings.apply_setting("cursor_size", 48,
                                    config_home=self.kde)
        r2 = settings.apply_setting("double_click_ms", 700,
                                    config_home=self.kde)
        self.assertTrue(r1["applied"] and r2["applied"])
        self.assertEqual(_read(self.kde, "kdeglobals",
                               "Mouse", "cursorSize"), "48")
        self.assertEqual(_read(self.kde, "kdeglobals", "KDE",
                               "DoubleClickInterval"), "700")

    def test_reduced_motion_kwinrc(self):
        settings.apply_setting("reduced_motion", True,
                               config_home=self.kde)
        self.assertEqual(_read(self.kde, "kwinrc",
                               "Compositing",
                               "AnimationSpeed"), "0")

    def test_colorblind_writes_both_keys(self):
        settings.apply_setting("colorblind", "deuteranopia",
                               config_home=self.kde)
        self.assertEqual(
            _read(self.kde, "kwinrc", "Plugins",
                  "kwin_colorblindnessEnabled"), "true")
        self.assertEqual(
            _read(self.kde, "kwinrc",
                  "Effect-ColorBlindnessCorrection",
                  "CorrectionType"), "deuteranopia")

    def test_sticky_keys_kaccessrc(self):
        settings.apply_setting("sticky_keys", True,
                               config_home=self.kde)
        self.assertEqual(_read(self.kde, "kaccessrc",
                               "Keyboard", "StickyKeys"),
                         "true")

    def test_interface_scale_env_script(self):
        result = settings.apply_setting(
            "interface_scale", 1.5, config_home=self.kde)
        path = Path(self.kde) / "plasma-workspace/env" \
            / "10-dayo-access-scale.sh"
        self.assertTrue(path.is_file())
        self.assertIn("QT_SCALE_FACTOR=1.5",
                      path.read_text())
        settings.apply_setting("interface_scale", 1.0,
                               config_home=self.kde)
        self.assertFalse(path.exists())

    def test_high_contrast_no_candidate(self):
        result = settings.apply_setting(
            "high_contrast", True, config_home=self.kde,
            share_roots=[self.base / "empty"])
        self.assertFalse(result["applied"])
        self.assertIn("no high-contrast", result["detail"])

    def test_high_contrast_detected_candidate(self):
        lookfeel = self.base / "look-and-feel" \
            / "org.kde.breeze-highcontrast.desktop"
        lookfeel.mkdir(parents=True)
        seen = []

        def runner(argv):
            seen.append(argv)
            # Simulate the tool writing kdeglobals.
            settings.apply_setting(
                "cursor_size", 24, config_home=self.kde)
            kdeconfig.write_value(
                "kdeglobals", "KDE", "LookAndFeelPackage",
                "org.kde.breeze-highcontrast.desktop",
                config_home=self.kde)
            return 0, "", ""

        result = settings.apply_setting(
            "high_contrast", True, config_home=self.kde,
            runner=runner,
            share_roots=[self.base / "look-and-feel"])
        self.assertTrue(result["applied"], result)
        self.assertEqual(seen[0][0],
                         "plasma-apply-lookandfeel")

    def test_validation_rejects(self):
        with self.assertRaises(settings.SettingError):
            settings.validate_value("text_scale", 9.9)
        with self.assertRaises(settings.SettingError):
            settings.validate_value("nope", 1)
        clean, errors = settings.validate_dict(
            {"bogus": 1, "cursor_size": "big"})
        self.assertEqual(len(errors), 2)

    def test_kwriteconfig_argv_via_runner(self):
        seen = []

        def runner(argv):
            seen.append(argv)
            # Simulate kwriteconfig actually writing.
            kdeconfig._direct_write(
                "kdeglobals", "Mouse", "cursorSize", "36",
                self.kde)
            return 0, "", ""

        result = kdeconfig.write_value(
            "kdeglobals", "Mouse", "cursorSize", 36,
            config_home=self.kde, runner=runner)
        self.assertTrue(result["applied"])
        self.assertTrue(seen[0][0].endswith("kwriteconfig6"))
        self.assertIn("--file", seen[0])

    def test_wallpaper_luminance_ppm(self):
        ppm = self.base / "wall.ppm"
        # 2x1 P6, maxval 255: black pixel + white pixel.
        ppm.write_bytes(b"P6\n2 1\n255\n"
                        + bytes([0, 0, 0, 255, 255, 255]))
        lum = settings.wallpaper_luminance(ppm)
        self.assertEqual(lum, 0.5)
        advice = settings.wallpaper_advice(ppm)
        self.assertIn("luminance", advice)
        jpg = self.base / "wall.jpg"
        jpg.write_bytes(b"\xff\xd8\xff fake jpeg")
        self.assertIsNone(settings.wallpaper_luminance(jpg))


class EngineProfileTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.home = self.base / "home"
        self.kde = str(self.home / ".config")

    def test_apply_and_undo(self):
        engine.apply_settings({"text_scale": 1.5},
                              config_home=self.kde)
        engine.apply_settings({"text_scale": 1.25},
                              config_home=self.kde)
        result = engine.undo(config_home=self.kde)
        self.assertTrue(result["undone"])
        state = access_config.load_state()
        self.assertEqual(state["settings"]["text_scale"],
                         1.5)

    def test_reset_defaults(self):
        engine.apply_settings({"text_scale": 1.75},
                              config_home=self.kde)
        engine.reset_defaults(config_home=self.kde)
        state = access_config.load_state()
        self.assertEqual(state["settings"]["text_scale"],
                         1.0)

    def test_profile_significant_gate(self):
        result = engine.switch_profile(
            "high_contrast", config_home=self.kde)
        self.assertFalse(result["switched"])
        self.assertTrue(result["needs_confirmation"])

    def test_profile_low_vision_applies(self):
        result = engine.switch_profile(
            "low_vision", config_home=self.kde,
            confirm_significant=True)
        self.assertTrue(result["switched"], result)
        font = _read(self.kde, "kdeglobals", "General",
                     "font")
        self.assertIn(",15,", font)

    def test_custom_profile_crud(self):
        profiles.create_profile("mine", {"text_scale": 1.4})
        self.assertIn("mine", profiles.all_profiles())
        profiles.rename_profile("mine", "mine2")
        self.assertIn("mine2", profiles.all_profiles())
        profiles.delete_profile("mine2")
        self.assertNotIn("mine2",
                         profiles.all_profiles())
        with self.assertRaises(ValueError):
            profiles.create_profile("low_vision", {})

    def test_export_import_roundtrip(self):
        profiles.create_profile(
            "travel", {"cursor_size": 36},
            description="test profile")
        path = self.base / "travel.json"
        profiles.export_profile("travel", path)
        profiles.delete_profile("travel")
        result = profiles.import_profile(path)
        self.assertIn("travel", result["imported_as"])
        self.assertEqual(
            result["profile"]["settings"]["cursor_size"],
            36)

    def test_import_rejects_bad_files(self):
        bad = self.base / "bad.json"
        bad.write_text(json.dumps(
            {"dayo-accessibility-profile": 1,
             "settings": {"evil_key": True}}))
        with self.assertRaises(ValueError):
            profiles.import_profile(bad)
        bad2 = self.base / "bad2.json"
        bad2.write_text(json.dumps({"settings": {}}))
        with self.assertRaises(ValueError):
            profiles.import_profile(bad2)
        bad3 = self.base / "bad3.json"
        bad3.write_text(json.dumps(
            {"dayo-accessibility-profile": 1,
             "settings": {"text_scale": 99}}))
        with self.assertRaises(ValueError):
            profiles.import_profile(bad3)


class ScreenReaderTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.home = self.base / "home"
        self.bindir = self.base / "bin"
        self.bindir.mkdir()
        stub = self.bindir / "orca"
        stub.write_text("#!/bin/sh\necho 'Orca 47.0'\n")
        stub.chmod(0o755)

    def test_status_absent_honest(self):
        with mock.patch.dict(os.environ, {"PATH": ""}):
            status = screenreader.status()
        self.assertFalse(status["orca_present"])
        self.assertIn("not installed", status["detail"])

    def test_enable_disable_autostart(self):
        path = str(self.bindir) + os.pathsep \
            + os.environ.get("PATH", "")
        launched = []

        class FakeProc:
            pid = 4242

        def fake_popen(argv):
            launched.append(argv)
            return FakeProc()

        with mock.patch.dict(os.environ, {"PATH": path}):
            result = screenreader.enable(autostart=True,
                                         popen=fake_popen)
            self.assertTrue(result["enabled"])
            self.assertTrue(launched[0][0].endswith("orca"))
            autostart = screenreader.autostart_path()
            self.assertTrue(autostart.is_file())
            self.assertIn("Exec=orca",
                          autostart.read_text())
            removed = []
            rc = screenreader.disable(
                pkill_runner=lambda a: (0, "", ""))
            self.assertTrue(rc["disabled"])
            self.assertFalse(autostart.is_file())


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_espeak_argv(self):
        argv = speech.build_argv("espeak-ng", "hello world",
                                 voice="en", rate=900,
                                 pitch=50, volume=100)
        self.assertIn("450", argv)  # clamped rate
        self.assertEqual(argv[-1], "hello world")
        long_argv = speech.build_argv(
            "espeak-ng", "x" * 300)
        self.assertIn("-f", long_argv)

    def test_spd_say_argv(self):
        argv = speech.build_argv("speech-dispatcher",
                                 "hi", rate=175, pitch=50)
        self.assertIn("0", argv)  # neutral rate offset

    def test_piper_argv_and_model_required(self):
        argv = speech.build_argv(
            "piper", "hi", rate=350, model="/v/en.onnx")
        idx = argv.index("--length-scale")
        self.assertEqual(argv[idx + 1], "0.5")
        with self.assertRaises(speech.SpeechError):
            speech.build_argv("piper", "hi")

    def test_say_with_fake_runner(self):
        seen = []

        def runner(argv, stdin=None):
            seen.append((argv, stdin))
            return 0, "", ""

        result = speech.say("hello there",
                            engine_name="espeak-ng",
                            runner=runner)
        self.assertTrue(result["spoken"])
        self.assertEqual(seen[0][0][-1], "hello there")

    def test_voice_install_remove_file_url(self):
        src = self.base / "voice.onnx"
        src.write_bytes(b"FAKEONNX" * 100)
        Path(str(src) + ".json").write_text("{}")
        with self.assertRaises(speech.SpeechError):
            speech.install_voice(src.as_uri())
        result = speech.install_voice(
            src.as_uri(), confirm=True)
        self.assertTrue(result["installed"])
        self.assertTrue(result["config_found"])
        removed = speech.remove_voice("voice.onnx",
                                      confirm=True)
        self.assertIn("voice.onnx", removed["removed"])
        with self.assertRaises(speech.SpeechError):
            speech.remove_voice("voice.onnx",
                                confirm=True)

    def test_remove_refuses_unmanaged(self):
        with self.assertRaises(speech.SpeechError):
            speech.remove_voice("system-voice.onnx",
                                confirm=True)


class DictationTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_transcribe_argv_shapes(self):
        argv = dictation.build_transcribe_argv(
            "whisper-cli", "/m.gguf", "a.wav",
            language="en", out_dir="/tmp/o")
        self.assertIn("-otxt", argv)
        self.assertIn("en", argv)
        argv2 = dictation.build_transcribe_argv(
            "whisper", "/m.pt", "a.wav")
        self.assertIn("--output_format", argv2)

    def test_transcribe_fake_runner_no_leak(self):
        def runner(argv):
            out = Path(argv[argv.index("-of") + 1]
                       + ".txt")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("hello dictated world")
            return 0, "", ""

        result = dictation.transcribe(
            "fake.wav", model="/m.gguf", runner=runner)
        self.assertEqual(result["text"],
                         "hello dictated world")
        audit_text = audit.audit_path().read_text()
        self.assertNotIn("hello dictated world",
                         audit_text)

    def test_dictate_requires_confirm(self):
        with self.assertRaises(dictation.DictationError):
            dictation.dictate(confirm=False)

    def test_dictate_pipeline_deletes_recording(self):
        def runner(argv, timeout=300):
            if "pw-record" in argv[0] or "parec" \
                    in argv[0] or "ffmpeg" in argv[0] \
                    or "arecord" in argv[0]:
                Path(argv[-1]).write_bytes(b"RIFFfake")
                return 0, "", ""
            out = Path(argv[argv.index("-of") + 1] + ".txt")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("spoken words")
            return 0, "", ""

        result = dictation.dictate(seconds=3,
                                   confirm=True,
                                   runner=runner,
                                   model="/m.gguf")
        self.assertEqual(result["text"], "spoken words")
        self.assertTrue(result["recording_deleted"])
        wav = access_config.data_home() / "dictation.wav"
        self.assertFalse(wav.exists())


class HearingTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_balance_argv_math(self):
        argv = hearing.pactl_argv("balance", balance=0.5)
        self.assertEqual(argv[-2:], ["75%", "25%"])
        argv = hearing.pactl_argv("balance", balance=-1.0)
        self.assertEqual(argv[-2:], ["0%", "100%"])

    def test_volume_clamped(self):
        argv = hearing.pactl_argv("volume", percent=999)
        self.assertEqual(argv[-1], "999%")  # raw builder
        seen = []
        hearing.set_volume(
            999, runner=lambda a: seen.append(a) or (0, ""))
        self.assertEqual(seen[0][-1], "150%")  # clamped

    def test_mono_cycle(self):
        def runner(argv):
            return (0, "17\n", "")
        result = hearing.set_mono(True, runner=runner)
        self.assertEqual(result["module_index"], "17")
        off = hearing.set_mono(False, runner=runner)
        self.assertFalse(off["mono"])

    def test_visual_alert_toggle(self):
        result = hearing.visual_alert("t", "b",
                                      runner=lambda a: (0, ""))
        self.assertFalse(result["shown"])  # off by default
        state = access_config.load_state()
        state["hearing"]["visual_alerts"] = True
        state["hearing"]["duration_s"] = 7
        access_config.save_state(state)
        seen = []
        result = hearing.visual_alert(
            "t", "b",
            runner=lambda a: seen.append(a) or (0, ""))
        self.assertTrue(result["shown"])
        self.assertIn("--expire-time=7000", seen[0])


class OskIntentCliTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        self.home = self.base / "home"
        self.kde = str(self.home / ".config")

    def test_osk_plan_priority(self):
        tools = {"ydotool": "/bin/ydotool",
                 "wtype": "/bin/wtype",
                 "xdotool": None}
        plan = osk.plan_key("Return", tools=tools)
        self.assertEqual(plan["method"], "ydotool")
        self.assertEqual(plan["argv"][-1], "28")
        plan = osk.plan_key("a", tools={"ydotool": None,
                                        "wtype": "/bin/wtype",
                                        "xdotool": None})
        self.assertEqual(plan["method"], "wtype")
        plan = osk.plan_key("a", tools={})
        self.assertEqual(plan["method"], "none")

    def test_osk_type_text_clipboard_honest(self):
        tools = {"ydotool": None, "wtype": None,
                 "xdotool": None, "wl-copy": "/bin/wl-copy",
                 "xclip": None, "xsel": None}
        result = osk.plan_type_text(
            "hello", tools=tools,
            runner=lambda argv, stdin=None: (0, "", ""))
        self.assertFalse(result["executed"])
        self.assertIn("copied", result["detail"])

    def test_osk_layout_bundled(self):
        loaded = osk.load_layout(
            "en", share_root=str(
                PKG / "usr/share/dayoos-accessibility/layouts"))
        self.assertEqual(loaded["layout"]["name"], "en")
        missing = osk.load_layout("xx")
        self.assertEqual(missing["layout"]["name"], "en")
        self.assertIn("note", missing)

    def test_intent_text_larger(self):
        result = engine.handle_intent(
            "make the text larger", config_home=self.kde)
        self.assertTrue(result["executed"], result)
        self.assertEqual(result["to"], 1.25)

    def test_intent_high_contrast_gate(self):
        result = engine.handle_intent(
            "enable high contrast", config_home=self.kde)
        self.assertTrue(result["needs_confirmation"])
        self.assertFalse(result["executed"])

    def test_intent_screen_reader_unavailable(self):
        with mock.patch.dict(os.environ, {"PATH": ""}):
            result = engine.handle_intent(
                "turn on the screen reader", confirm=True)
        self.assertFalse(result["executed"])
        self.assertIn("not installed", result["detail"])

    def test_cli_status_set_get(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = ":".join(
            str(ROOT / "packages" / extra
                / "usr" / "lib" / "python3"
                / "dist-packages")
            for extra in ("dayoos-accessibility",
                          "dayoos-ai"))
        cli = [sys.executable,
               str(PKG / "usr" / "bin" / "dayo-access")]

        def run(*args):
            return subprocess.run(cli + list(args),
                                  capture_output=True,
                                  text=True, env=env,
                                  timeout=120)

        self.assertEqual(run("--version").returncode, 0)
        proc = run("status")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("dayo-accessibility", proc.stdout)
        proc = run("set", "cursor_size", "36")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = run("get", "cursor_size")
        self.assertIn("36", proc.stdout)
        proc = run("stt", "dictate")
        self.assertEqual(proc.returncode, 3)
        proc = run("apply-profile", "high_contrast")
        self.assertEqual(proc.returncode, 3)


if __name__ == "__main__":
    unittest.main()
