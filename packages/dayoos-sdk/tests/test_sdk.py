"""Phase 20 Dayo SDK tests.

Proves what is provable without Qt6/flatpak/cargo in the
sandbox: template generation for all 12 templates, manifest
(AppStream + desktop) generation/validation roundtrips,
permission linting, real DEB builds via dpkg-deb, build/test
failure propagation (never a fake success), doctor honesty,
and CLI exit codes. GUI rendering, C++ compilation, Flatpak
builds and sandboxed runs remain host items.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "packages" / "dayoos-sdk"
for extra in ("dayoos-sdk", "dayoos-devices",
              "dayoos-updates", "dayoos-appcenter"):
    sys.path.insert(0, str(ROOT / "packages" / extra
                           / "usr" / "lib" / "python3"
                           / "dist-packages"))

from dayo_sdk import (config, doctor, engine, files,  # noqa: E402
                      manifest, notify, packaging,
                      permissions, project, settings,
                      systeminfo, templates)


def _env(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    base = Path(tmp.name)
    patcher = mock.patch.dict(os.environ, {
        "HOME": str(base / "home"),
        "DAYO_SDK_HOME": str(base / "conf"),
        "DAYO_SDK_DATA": str(base / "data"),
        "XDG_CONFIG_HOME": str(base / "xdg"),
        "XDG_DATA_HOME": str(base / "xdgdata"),
    })
    patcher.start()
    case.addCleanup(patcher.stop)
    (base / "home").mkdir(parents=True, exist_ok=True)
    return base


def _valid_dayofile(**over):
    data = {
        "app_id": "org.example.Hello",
        "name": "Hello",
        "version": "1.0.0",
        "developer": {"name": "Dev", "email": "d@e.x"},
        "summary": "Says hello.",
        "license": "MIT",
        "categories": ["Utility"],
        "icon": "resources/icon.svg",
        "entry_point": "src/main.py",
        "kind": "gui",
        "architectures": ["x86_64"],
        "permissions": ["notifications"],
    }
    data.update(over)
    return data


class SystemApiTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_os_cpu_mem_shapes(self):
        osinfo = systeminfo.os_info()
        self.assertIn("kernel", osinfo)
        self.assertIn("machine", osinfo)
        cpu = systeminfo.cpu_info()
        self.assertGreaterEqual(cpu["logical_cores"], 1)
        mem = systeminfo.memory_info()
        self.assertTrue(mem["total_bytes"] is None or
                        mem["total_bytes"] > 0)
        storage = systeminfo.storage_info()
        self.assertGreaterEqual(storage["count"], 1)
        for row in storage["filesystems"]:
            self.assertIn("use_percent", row)

    def test_notify_honest_without_tool(self):
        with mock.patch("dayo_sdk.notify.shutil.which",
                        return_value=None):
            result = notify.send("t", "b")
        self.assertFalse(result["sent"])
        self.assertIn("notify-send", result["reason"])

    def test_notify_with_runner(self):
        result = notify.send(
            "t", "b", runner=lambda a: (0, "", ""))
        self.assertTrue(result["sent"])

    def test_notify_bad_urgency(self):
        with self.assertRaises(ValueError):
            notify.send("t", urgency="bogus",
                        runner=lambda a: (0, "", ""))

    def test_settings_fixture(self):
        cfg_home = self.base / "xdg"
        cfg_home.mkdir(parents=True)
        (cfg_home / "kdeglobals").write_text(
            "[Colors:Window]\nColorScheme=BreezeDark\n"
            "[KDE]\nLookAndFeelPackage=org.kde.breezedark.desktop\n")
        theme = settings.theme_info(str(cfg_home))
        self.assertTrue(theme["exists"])
        self.assertEqual(theme["color_scheme"], "BreezeDark")
        self.assertIn("breezedark", theme["look_and_feel"])

    def test_settings_missing_is_honest(self):
        theme = settings.theme_info(str(self.base / "nope"))
        self.assertFalse(theme["exists"])

    def test_files_access_scopes(self):
        home = Path.home()
        result = files.check_access(
            str(home / "Documents" / "a.txt"),
            ["filesystem:xdg-documents"])
        self.assertTrue(result["allowed"])
        denied = files.check_access(
            str(home / "secret.txt"), ["network"])
        self.assertFalse(denied["allowed"])

    def test_file_dialog_headless(self):
        result = files.open_dialog()
        self.assertIsNone(result["path"])
        self.assertTrue(result["detail"])


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_known_mapping(self):
        result = permissions.validate_permissions(
            ["network", "notifications", "gpu"])
        self.assertTrue(result["valid"])
        self.assertIn("--share=network",
                      result["flatpak_args"])
        self.assertIn(
            "--talk-name=org.freedesktop.Notifications",
            result["flatpak_args"])

    def test_denied_escalation(self):
        for bad in ("root", "sudo", "admin", "filesystem:host"):
            result = permissions.validate_permissions([bad])
            self.assertFalse(result["valid"], bad)

    def test_unknown_and_declared_only(self):
        result = permissions.validate_permissions(["teleport"])
        self.assertFalse(result["valid"])
        result = permissions.validate_permissions(["camera"])
        self.assertTrue(result["valid"])
        self.assertTrue(any("declared-only" in w
                            for w in result["warnings"]))

    def test_home_write_warns(self):
        result = permissions.validate_permissions(
            ["filesystem:home"])
        self.assertTrue(any("broad" in w
                            for w in result["warnings"]))


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_app_id_validation(self):
        self.assertTrue(manifest.validate_app_id(
            "org.dayoos.Hello"))
        for bad in ("Hello", "1app.example", ".app", "",
                    "org..App"):
            self.assertFalse(manifest.validate_app_id(bad),
                             bad)

    def test_dayofile_validation(self):
        self.assertTrue(manifest.validate_dayofile(
            _valid_dayofile())["valid"])
        broken = _valid_dayofile(app_id="nope")
        self.assertFalse(manifest.validate_dayofile(
            broken)["valid"])
        denied = _valid_dayofile(permissions=["root"])
        self.assertFalse(manifest.validate_dayofile(
            denied)["valid"])

    def test_metainfo_roundtrip(self):
        xml = manifest.generate_metainfo(_valid_dayofile())
        check = manifest.validate_metainfo(xml)
        self.assertTrue(check["valid"], check)
        self.assertIn("<id>org.example.Hello</id>", xml)
        self.assertIn("org.example.Hello.desktop", xml)

    def test_desktop_roundtrip(self):
        text = manifest.generate_desktop(_valid_dayofile())
        check = manifest.validate_desktop(text)
        self.assertTrue(check["valid"], check)
        self.assertIn("Exec=main.py", text)

    def test_icon_validation(self):
        svg = self.base / "icon.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0 0 64 64"></svg>')
        self.assertTrue(manifest.validate_icon(svg)["valid"])
        bad = self.base / "bad.svg"
        bad.write_text("<svg></svg>")
        self.assertFalse(manifest.validate_icon(bad)["valid"])
        missing = self.base / "missing.svg"
        self.assertFalse(
            manifest.validate_icon(missing)["valid"])


class TemplateTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_all_templates_present(self):
        listed = templates.list_templates()
        self.assertEqual(len(listed), 12)
        for template in listed:
            self.assertTrue(template["present"],
                            template["id"])

    def test_create_and_validate_every_template(self):
        for tid in templates.TEMPLATES:
            dest_parent = self.base / tid
            dest_parent.mkdir(parents=True)
            result = templates.create_project(
                "Probe App", tid, dest_parent=str(dest_parent))
            project = Path(result["path"])
            self.assertTrue((project / "dayo.json").is_file(),
                            tid)
            # No placeholders left in dayo.json.
            text = (project / "dayo.json").read_text()
            self.assertNotIn("{{APP_", text, tid)
            check = manifest.validate_project(project)
            self.assertTrue(check["valid"],
                            (tid, check["errors"]))

    def test_create_substitutes_sources(self):
        result = templates.create_project(
            "Probe App", "basic-python-qt",
            dest_parent=str(self.base))
        main = Path(result["path"]) / "src" / "main.py"
        self.assertNotIn("{{APP_NAME}}", main.read_text())
        self.assertIn("Probe App", main.read_text())

    def test_background_service_unit_renamed(self):
        result = templates.create_project(
            "Ticker", "background-service",
            dest_parent=str(self.base))
        unit = Path(result["path"]) / "resources" / \
            "ticker.service"
        self.assertTrue(unit.is_file(), unit)

    def test_unknown_template_and_existing_dest(self):
        with self.assertRaises(templates.TemplateError):
            templates.create_project(
                "X", "no-such-template",
                dest_parent=str(self.base))
        templates.create_project(
            "Dup", "basic-python-qt",
            dest_parent=str(self.base))
        with self.assertRaises(templates.TemplateError):
            templates.create_project(
                "Dup", "basic-python-qt",
                dest_parent=str(self.base))


class ProjectPackagingTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)
        result = templates.create_project(
            "SysInfo", "system-utility",
            dest_parent=str(self.base))
        self.project = Path(result["path"])

    def test_build_and_test_roundtrip(self):
        built = project.build(self.project)
        self.assertTrue(built["built"], built)
        tested = project.test(self.project)
        self.assertTrue(tested["passed"], tested)

    def test_run_cli_template(self):
        ran = project.run_project(self.project)
        self.assertTrue(ran["launched"], ran)

    def test_failing_test_propagates(self):
        (self.project / "tests" / "test_fail.py").write_text(
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_x(self):\n"
            "        self.assertTrue(False)\n")
        result = project.test(self.project)
        self.assertFalse(result["passed"])

    def test_failing_build_command_propagates(self):
        data = json.loads(
            (self.project / "dayo.json").read_text())
        data["build"] = {"command": ["false"]}
        (self.project / "dayo.json").write_text(
            json.dumps(data))
        result = project.build(self.project)
        self.assertFalse(result["built"])

    def test_clean_removes_dist(self):
        dist = self.project / "dist"
        dist.mkdir(exist_ok=True)
        (dist / "x.deb").write_bytes(b"x")
        result = project.clean(self.project)
        self.assertTrue(result["cleaned"])
        self.assertFalse(dist.exists())

    @unittest.skipUnless(shutil.which("dpkg-deb"),
                         "dpkg-deb absent")
    def test_build_real_deb(self):
        result = packaging.build_deb(self.project)
        deb = Path(result["path"])
        self.assertTrue(deb.is_file())
        self.assertGreater(deb.stat().st_size, 0)
        self.assertEqual(result["sha256"],
                         packaging._sha256(deb))
        self.assertTrue(Path(result["sha256sums"]).is_file())
        rc, out, _ = packaging._runner(
            ["dpkg-deb", "--contents", str(deb)])
        self.assertEqual(rc, 0)
        self.assertIn("metainfo", out)
        self.assertIn("applications", out)

    def test_build_deb_refuses_invalid_project(self):
        data = json.loads(
            (self.project / "dayo.json").read_text())
        data["app_id"] = "not-valid"
        (self.project / "dayo.json").write_text(
            json.dumps(data))
        with self.assertRaises(packaging.PackageError):
            packaging.build_deb(self.project)

    def test_flatpak_manifest_generation(self):
        result = packaging.build_flatpak_manifest(
            self.project)
        manifest_data = json.loads(
            Path(result["path"]).read_text())
        self.assertEqual(manifest_data["app-id"],
                         "org.dayoos.SysInfo")
        self.assertIn("NOT run by the SDK",
                      result["detail"])

    def test_install_requires_confirmation(self):
        with self.assertRaises(packaging.PackageError):
            packaging.install_deb("/nonexistent.deb")


class DoctorEngineCliTests(unittest.TestCase):
    def setUp(self):
        self.base = _env(self)

    def test_doctor_honest(self):
        report = doctor.run_doctor()
        tools = {t["tool"]: t for t in report["tools"]}
        self.assertTrue(tools["python3"]["present"])
        self.assertEqual(report["payload"]["template_count"],
                         12)

    def test_engine_info(self):
        info = engine.sdk_info()
        self.assertEqual(info["version"], "1.0.0")
        self.assertTrue(info["languages"]["python"]["supported"])
        self.assertFalse(
            info["languages"]["rust"]["supported"])
        self.assertFalse(
            info["languages"]["javascript"]["supported"])

    def _cli(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = ":".join(
            str(ROOT / "packages" / extra
                / "usr" / "lib" / "python3" / "dist-packages")
            for extra in ("dayoos-sdk", "dayoos-devices",
                          "dayoos-updates", "dayoos-appcenter"))
        return subprocess.run(
            [sys.executable, str(PKG / "usr" / "bin" / "dayo"),
             *args], capture_output=True, text=True, env=env,
            timeout=180, cwd=str(self.base))

    def test_cli_version_doctor(self):
        self.assertEqual(self._cli("--version").returncode, 0)
        proc = self._cli("doctor")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("tools present", proc.stdout)

    def test_cli_create_validate_package(self):
        proc = self._cli("create", "CliApp",
                         "--template", "system-utility")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self._cli("validate", "cliapp")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        proc = self._cli("build", "cliapp")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        if shutil.which("dpkg-deb"):
            proc = self._cli("package", "--format", "deb",
                             "cliapp")
            self.assertEqual(proc.returncode, 0,
                             proc.stdout + proc.stderr)

    def test_cli_install_refusal(self):
        proc = self._cli("install", "whatever.deb")
        self.assertEqual(proc.returncode, 3)

    def test_cli_unknown_command(self):
        proc = self._cli("frobnicate")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
