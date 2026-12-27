"""Tests for the Dayo Universal Compatibility engine.

Real binaries (wine/flatpak/waydroid/darling) are unavailable in the sandbox,
so those are exercised through stub executables placed on PATH that record
their invocations — this validates Dayo's orchestration, confirmation guards
and detection logic, not the runtimes themselves.  DEB handling is tested
with a real .deb built by dpkg-deb (present on Debian/Ubuntu).
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]
        / "usr" / "lib" / "python3" / "dist-packages"),
)

from dayo_compat import engine as eng  # noqa: E402


def write_stub(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/usr/bin/env python3\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


FLATPAK_STUB = '''
import os, sys
from pathlib import Path
state = Path(__file__).resolve().parent / "flatpak-apps.txt"
args = sys.argv[1:]
if args[:1] == ["--version"]:
    print("Flatpak 1.16.0")
elif args[:1] == ["list"]:
    if state.exists():
        sys.stdout.write(state.read_text())
elif args[:1] == ["remote-ls"]:
    print("org.kde.okular\\tOkular\\t24.08")
elif args[:1] == ["install"]:
    app = args[-1]
    with open(state, "a") as fh:
        fh.write(f"App {app}\\t{app}\\t1.0\\t1 MB\\n")
    print("installed", app)
elif args[:1] == ["uninstall"]:
    app = args[-1]
    lines = [l for l in (state.read_text().splitlines() if state.exists() else [])
             if app not in l]
    state.write_text("\\n".join(lines) + ("\\n" if lines else ""))
    print("removed", app)
elif args[:1] == ["update"]:
    print("update complete")
elif args[:1] == ["repair"]:
    print("1 inconsistencies fixed")
else:
    print("stub flatpak: unhandled", args, file=sys.stderr); sys.exit(2)
'''

WINE_STUB = '''
import os, sys
from pathlib import Path
args = sys.argv[1:]
prefix = Path(os.environ.get("WINEPREFIX", "."))
if args[:1] == ["--version"]:
    print("wine-9.0 (Ubuntu 9.0~repack-1)")
elif args[:2] == ["wineboot", "--init"]:
    prefix.mkdir(parents=True, exist_ok=True)
    (prefix / "system.reg").write_text("stub registry\\n")
    (prefix / "user.reg").write_text("stub user registry\\n")
    (prefix / "drive_c").mkdir(exist_ok=True)
    (prefix / ".stub-env").write_text(
        "WINEARCH=" + os.environ.get("WINEARCH", "") + "\\n" +
        "WINEESYNC=" + os.environ.get("WINEESYNC", "") + "\\n")
    print("wineboot init done")
elif args[:2] == ["wineboot", "-u"]:
    (prefix / ".stub-updated").write_text("updated\\n")
    print("wineboot update done")
elif args and (args[0] == "start" or args[0] == "msiexec"):
    with open(prefix / ".stub-invocations", "a") as fh:
        fh.write(" ".join(args) + "\\n")
    if os.environ.get("STUB_WINE_FAIL"):
        print("stub wine failure", file=sys.stderr); sys.exit(3)
    print("ran:", " ".join(args))
else:
    print("stub wine: unhandled", args, file=sys.stderr); sys.exit(2)
'''

WAYDROID_STUB = '''
import os, sys
from pathlib import Path
state = Path(__file__).resolve().parent / "waydroid-apks.txt"
args = sys.argv[1:]
if args[:1] == ["--version"]:
    print("Waydroid 1.5.0")
elif args[:1] == ["status"]:
    print("Session: RUNNING\\nContainer: RUNNING")
elif args[:1] == ["init"]:
    print("Downloaded images (stub)")
elif args[:2] == ["app", "list"]:
    print("org.example.app\\tExample\\t1.0")
elif args[:2] == ["app", "install"]:
    with open(state, "a") as fh:
        fh.write(args[-1] + "\\n")
    print("installed", args[-1])
elif args[:2] == ["app", "remove"]:
    print("removed", args[-1])
else:
    print("stub waydroid: unhandled", args, file=sys.stderr); sys.exit(2)
'''


class CompatTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-compat-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.stub_dir = self.tmp / "bin"
        self.stub_dir.mkdir()
        self.data_home = self.tmp / "xdg-data"
        self.data_home.mkdir()
        self._old_env = {k: os.environ.get(k) for k in
                         ("PATH", "XDG_DATA_HOME", "WINEARCH")}
        os.environ["XDG_DATA_HOME"] = str(self.data_home)
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        for key, value in self._old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def use_stubs(self, *names):
        bodies = {"flatpak": FLATPAK_STUB, "wine64": WINE_STUB,
                  "wine": WINE_STUB, "wineserver": "import sys; sys.exit(0)\n",
                  "waydroid": WAYDROID_STUB}
        for name in names:
            write_stub(self.stub_dir, name, bodies[name])
        os.environ["PATH"] = f"{self.stub_dir}:{self._old_env.get('PATH', '')}"


class DetectionTests(CompatTestCase):
    def test_linux_not_misreported_without_flatpak(self):
        os.environ["PATH"] = str(self.tmp / "empty")
        (self.tmp / "empty").mkdir(exist_ok=True)
        st = eng.linux_status()
        self.assertIsNone(st["binaries"]["flatpak"])
        flatpak_check = [c for c in st["checks"]
                         if c["name"] == "flatpak binary"][0]
        self.assertEqual(flatpak_check["level"], "warn")

    def test_linux_status_with_flatpak_stub(self):
        self.use_stubs("flatpak")
        st = eng.linux_status()
        self.assertTrue(st["installed"])
        self.assertIn("Flatpak", st["version"] or "")

    def test_windows_status_honest_when_absent(self):
        os.environ["PATH"] = str(self.tmp / "empty2")
        (self.tmp / "empty2").mkdir(exist_ok=True)
        st = eng.windows_status()
        self.assertFalse(st["installed"])
        self.assertIn("malware", st["warning"])

    def test_android_checks_binder_wayland_gpu(self):
        fake_dev = self.tmp / "dev"
        fake_dev.mkdir()
        self.assertFalse(eng.binder_status(str(fake_dev))["ok"])
        (fake_dev / "binder").write_text("")
        self.assertTrue(eng.binder_status(str(fake_dev))["ok"])

        ok, _ = eng.wayland_session({"XDG_SESSION_TYPE": "wayland"})
        self.assertTrue(ok)
        ok, _ = eng.wayland_session({"XDG_SESSION_TYPE": "x11"})
        self.assertFalse(ok)

        vendor, detail = eng.gpu_vendor("01:00.0 VGA: NVIDIA Corporation")
        self.assertEqual(vendor, "nvidia")
        self.assertIn("black screen", detail)
        vendor, _ = eng.gpu_vendor("00:02.0 VGA: Intel Corporation UHD")
        self.assertEqual(vendor, "intel/amd")

    def test_macos_experimental_and_absent(self):
        os.environ["PATH"] = str(self.tmp / "empty3")
        (self.tmp / "empty3").mkdir(exist_ok=True)
        st = eng.macos_status()
        self.assertFalse(st["installed"])
        self.assertTrue(st["experimental"])
        self.assertIn("EXPERIMENTAL", st["experimental_label"])
        self.assertIn("Apple proprietary", st["licence_note"])

    def test_macho_detection(self):
        f = self.tmp / "prog"
        f.write_bytes(b"\xcf\xfa\xed\xfe" + b"\x00" * 28)
        info = eng.macho_info(str(f))
        self.assertTrue(info["is_macho"])
        self.assertIn("64-bit", info["kind"])
        g = self.tmp / "notmach"
        g.write_bytes(b"hello world, not mach-o at all.....")
        self.assertFalse(eng.macho_info(str(g))["is_macho"])


class LinuxRuntimeTests(CompatTestCase):
    def setUp(self):
        super().setUp()
        self.use_stubs("flatpak")

    def test_flatpak_install_requires_confirmation(self):
        with self.assertRaises(eng.ConfirmationRequired):
            eng.flatpak_install("org.kde.okular")
        self.assertEqual(eng.flatpak_list(), [])
        result = eng.flatpak_install("org.kde.okular", confirm=True)
        self.assertEqual(result["installed"], "org.kde.okular")
        apps = eng.flatpak_list()
        self.assertEqual(len(apps), 1)
        with self.assertRaises(eng.ConfirmationRequired):
            eng.flatpak_remove("org.kde.okular")
        eng.flatpak_remove("org.kde.okular", confirm=True)
        self.assertEqual(eng.flatpak_list(), [])

    def test_flatpak_updates_parsed(self):
        updates = eng.flatpak_updates()
        self.assertEqual(updates[0]["id"], "org.kde.okular")

    def test_appimage_detect_integrate_no_execution(self):
        appimage = self.tmp / "CoolApp.AppImage"
        appimage.write_bytes(b"\x7fELF" + b"\x00" * 4 + b"AI\x02" + b"\x00" * 64)
        info = eng.appimage_info(str(appimage))
        self.assertTrue(info["is_appimage"])

        apps_dir = self.tmp / "applications"
        with self.assertRaises(eng.ConfirmationRequired):
            eng.appimage_integrate(str(appimage), applications_dir=str(apps_dir))
        self.assertFalse(apps_dir.exists())

        result = eng.appimage_integrate(str(appimage), confirm=True,
                                        applications_dir=str(apps_dir))
        self.assertTrue(Path(result["desktop_entry"]).is_file())
        self.assertIn("Exec=", Path(result["desktop_entry"]).read_text())
        self.assertTrue(Path(result["appimage"]).is_file())

        with self.assertRaises(eng.ConfirmationRequired):
            eng.appimage_launch(str(appimage))

    def test_appimage_rejects_non_appimage(self):
        f = self.tmp / "fake.AppImage"
        f.write_text("not an elf at all")
        self.assertFalse(eng.appimage_info(str(f))["is_appimage"])
        with self.assertRaises(eng.CompatError):
            eng.appimage_integrate(str(f), confirm=True,
                                   applications_dir=str(self.tmp / "apps"))


@unittest.skipUnless(shutil.which("dpkg-deb") and shutil.which("dpkg"),
                     "dpkg-deb/dpkg not available")
class DebTests(CompatTestCase):
    def _build_deb(self, arch):
        pkg = self.tmp / f"pkg-{arch}"
        (pkg / "DEBIAN").mkdir(parents=True)
        (pkg / "DEBIAN" / "control").write_text(
            "Package: dayo-test-pkg\n"
            "Version: 1.0\n"
            f"Architecture: {arch}\n"
            "Maintainer: Dayo Tests <test@example.com>\n"
            "Description: test package\n")
        deb = self.tmp / f"dayo-test-{arch}.deb"
        subprocess.run(["dpkg-deb", "--build", str(pkg), str(deb)],
                       check=True, capture_output=True)
        return deb

    def test_deb_info_and_arch_guard(self):
        deb = self._build_deb(eng.host_arch())
        info = eng.deb_info(str(deb))
        self.assertEqual(info["package"], "dayo-test-pkg")
        ok, _ = eng.deb_arch_supported(info)
        self.assertTrue(ok)

        other = "arm64" if eng.host_arch() != "arm64" else "amd64"
        info2 = eng.deb_info(str(self._build_deb(other)))
        ok, msg = eng.deb_arch_supported(info2)
        self.assertFalse(ok)
        self.assertIn("does NOT match", msg)
        with self.assertRaises(eng.CompatError):
            eng.deb_install(str(self.tmp / f"dayo-test-{other}.deb"),
                            confirm=True)

    def test_deb_install_requires_confirmation(self):
        deb = self._build_deb(eng.host_arch())
        with self.assertRaises(eng.ConfirmationRequired):
            eng.deb_install(str(deb))


class WineTests(CompatTestCase):
    def setUp(self):
        super().setUp()
        self.use_stubs("wine64", "wine", "wineserver")

    def test_prefix_lifecycle_and_profiles(self):
        with self.assertRaises(eng.ConfirmationRequired):
            eng.create_wine_prefix("testpfx", "gaming")
        self.assertEqual(eng.list_wine_prefixes(), [])

        result = eng.create_wine_prefix("testpfx", "gaming", confirm=True)
        prefixes = eng.list_wine_prefixes()
        self.assertEqual(len(prefixes), 1)
        self.assertTrue(prefixes[0]["valid"])
        self.assertEqual(prefixes[0]["profile"], "gaming")
        env_file = Path(result["path"]) / ".stub-env"
        self.assertIn("WINEESYNC=1", env_file.read_text())

        eng.create_wine_prefix("legacy1", "legacy", confirm=True)
        legacy = [p for p in eng.list_wine_prefixes()
                  if p["name"] == "legacy1"][0]
        self.assertIn("WINEARCH=win32",
                      (Path(legacy["path"]) / ".stub-env").read_text())

    def test_installer_requires_confirmation_and_runs_in_prefix(self):
        eng.create_wine_prefix("pfx", "desktop", confirm=True)
        installer = self.tmp / "setup.exe"
        installer.write_bytes(b"MZ-stub")
        with self.assertRaises(eng.ConfirmationRequired):
            eng.wine_run_installer("pfx", str(installer))
        prefix = eng.list_wine_prefixes()[0]
        invocations = Path(prefix["path"]) / ".stub-invocations"
        self.assertFalse(invocations.exists())

        result = eng.wine_run_installer("pfx", str(installer), confirm=True)
        self.assertTrue(Path(result["log"]).is_file())
        self.assertIn("setup.exe", invocations.read_text())
        self.assertIn("malware", result["warning_shown"])

        msi = self.tmp / "app.msi"
        msi.write_bytes(b"stub-msi")
        eng.wine_run_installer("pfx", str(msi), confirm=True)
        self.assertIn("msiexec", invocations.read_text())

        bad = self.tmp / "notes.txt"
        bad.write_text("not an installer")
        with self.assertRaises(eng.CompatError):
            eng.wine_run_installer("pfx", str(bad), confirm=True)

    def test_delete_prefix_requires_confirmation(self):
        eng.create_wine_prefix("gone", "default", confirm=True)
        with self.assertRaises(eng.ConfirmationRequired):
            eng.wine_delete_prefix("gone")
        eng.wine_delete_prefix("gone", confirm=True)
        self.assertEqual(eng.list_wine_prefixes(), [])


class AndroidTests(CompatTestCase):
    def setUp(self):
        super().setUp()
        self.use_stubs("waydroid")

    def test_status_with_stub(self):
        st = eng.android_status()
        self.assertTrue(st["installed"])
        self.assertIn("RUNNING", st["container_status"] or "")
        self.assertIn("GAPPS", st["gapps_note"])

    def test_apk_requires_confirmation(self):
        apk = self.tmp / "app.apk"
        apk.write_bytes(b"PK-stub-apk")
        with self.assertRaises(eng.ConfirmationRequired):
            eng.android_install_apk(str(apk))
        result = eng.android_install_apk(str(apk), confirm=True)
        self.assertEqual(Path(result["installed_apk"]).name, "app.apk")
        state = (self.stub_dir / "waydroid-apks.txt").read_text()
        self.assertIn("app.apk", state)
        self.assertIn("trust", result["warning"])

        not_apk = self.tmp / "app.zip"
        not_apk.write_bytes(b"PK")
        with self.assertRaises(eng.CompatError):
            eng.android_install_apk(str(not_apk), confirm=True)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0,
                     "running as root")
    def test_container_ops_require_root(self):
        with self.assertRaises(eng.CompatError) as ctx:
            eng.android_container("start", confirm=True)
        self.assertIn("administrator", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
