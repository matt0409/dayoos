"""Tests for the Dayo Universal App Center engine.

apt/flatpak are exercised through stub executables recording invocations
(the sandbox has no usable archive network); DEB fixtures use the real
dpkg-deb.  Repository editing is tested against a temporary apt root with
the root check monkeypatched out (the refusal path without root is tested
separately where deterministic).
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

_dist = (Path(__file__).resolve().parents[1]
         / "usr" / "lib" / "python3" / "dist-packages")
sys.path.insert(0, str(_dist))
# dayo_appcenter depends on dayo_compat (Phase 7 package, installed
# side-by-side in dist-packages on a real system).
_compat_dist = (Path(__file__).resolve().parents[2] / "dayoos-compat"
                / "usr" / "lib" / "python3" / "dist-packages")
sys.path.insert(0, str(_compat_dist))

from dayo_appcenter import engine as ac  # noqa: E402

FLATPAK_STUB = '''
import sys
from pathlib import Path
here = Path(__file__).resolve().parent
state = here / "flatpak-apps.txt"
args = sys.argv[1:]
def apps():
    if not state.exists():
        return []
    return [l.split("\\t") for l in state.read_text().splitlines() if l]
if args[:1] == ["--version"]:
    print("Flatpak 1.16.0")
elif args[:1] == ["list"]:
    for row in apps():
        print("\\t".join(row))
elif args[:1] == ["search"]:
    term = args[1] if len(args) > 1 else ""
    print("Name\\tDescription\\tApplication ID\\tVersion\\tBranch\\tRemotes")
    if term in "okular" or not term:
        print("Okular\\tDocument viewer\\torg.kde.okular\\t24.08\\tstable\\tflathub")
    if term in "gimp" or not term:
        print("GIMP\\tImage editor\\torg.gimp.GIMP\\t2.10\\tstable\\tflathub")
elif args[:3] == ["remote-ls", "--updates", "--columns=application,name,version"] or args[:2] == ["remote-ls", "--updates"]:
    print("org.kde.okular\\tOkular\\t24.08")
elif args[:1] == ["remote-list"]:
    print("flathub\\thttps://dl.flathub.org/repo/flathub.flatpakrepo\\t1")
    print("kdeapps\\thttps://distributions.kde.org/repoflatpak\\t1")
elif args[:2] == ["info", "--show-permissions"]:
    print("Context:\\nsockets=x11;wayland;\\nfilesystems=host;")
elif args[:1] == ["install"]:
    app = args[-1]
    with open(state, "a") as fh:
        fh.write(f"{app}\\t{app}\\t1.0\\t1 MB\\n")
    print("installed", app)
elif args[:1] == ["uninstall"]:
    app = args[-1]
    rows = [r for r in apps() if r and r[0] != app]
    if len(rows) == len(apps()):
        print("not installed", file=sys.stderr); sys.exit(1)
    state.write_text("".join("\\t".join(r) + "\\n" for r in rows))
    print("removed", app)
elif args[:1] == ["update"]:
    print("update complete")
elif args[:1] == ["repair"]:
    print("repair complete")
else:
    print("stub flatpak unhandled", args, file=sys.stderr); sys.exit(2)
'''

APT_CACHE_STUB = '''
import sys
from pathlib import Path
here = Path(__file__).resolve().parent
pkgs = (here / "apt-packages.txt").read_text().split()
args = sys.argv[1:]
if args[:1] == ["pkgnames"]:
    term = args[1] if len(args) > 1 else ""
    for p in pkgs:
        if term in p:
            print(p)
elif args[:1] == ["show"]:
    name = args[1]
    if name not in pkgs:
        print("E: No packages found", file=sys.stderr); sys.exit(100)
    arch = "arm64" if name == "foreignpkg" else "amd64"
    print(f"Package: {name}")
    print("Version: 1.2.3")
    print(f"Architecture: {arch}")
    print("Maintainer: Example Dev <dev@example.com>")
    print("Installed-Size: 2048")
    print("Depends: libc6 (>= 2.36)")
    print("Section: utils")
    print("Homepage: https://example.com")
    print(f"Description: The {name} example package")
    print(" Long description line.")
else:
    print("stub apt-cache unhandled", args, file=sys.stderr); sys.exit(2)
'''

APT_STUB = '''
import sys
args = sys.argv[1:]
if args[:2] == ["list", "--upgradable"]:
    print("Listing... Done")
    print("okular/stable 24.08 amd64 [upgradable from: 24.02]")
    print("gimp/stable 2.10 amd64 [upgradable from: 2.8]")
elif args[:1] == ["install"] or args[:1] == ["remove"]:
    print("stub apt-get " + " ".join(args))
    if "failme" in args:
        print("E: simulated failure", file=sys.stderr); sys.exit(100)
else:
    print("stub apt unhandled", args, file=sys.stderr); sys.exit(2)
'''

DPKG_QUERY_STUB = '''
import sys
print("okular\\t24.08\\tamd64")
print("gimp\\t2.10\\tamd64")
'''


def write_stub(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/usr/bin/env python3\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


class AppCenterTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-appcenter-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.stub_dir = self.tmp / "bin"
        self.stub_dir.mkdir()
        self.data_home = self.tmp / "xdg-data"
        self.state_home = self.tmp / "xdg-state"
        self.cache_home = self.tmp / "xdg-cache"
        for d in (self.data_home, self.state_home, self.cache_home):
            d.mkdir(parents=True)
        self._old = {k: os.environ.get(k) for k in
                     ("PATH", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")}
        os.environ["XDG_DATA_HOME"] = str(self.data_home)
        os.environ["XDG_STATE_HOME"] = str(self.state_home)
        os.environ["XDG_CACHE_HOME"] = str(self.cache_home)
        self.addCleanup(self._restore)
        write_stub(self.stub_dir, "flatpak", FLATPAK_STUB)
        write_stub(self.stub_dir, "apt-cache", APT_CACHE_STUB)
        write_stub(self.stub_dir, "apt-get", APT_STUB)
        write_stub(self.stub_dir, "apt", APT_STUB)
        write_stub(self.stub_dir, "dpkg-query", DPKG_QUERY_STUB)
        (self.stub_dir / "apt-packages.txt").write_text(
            "okular gimp foreignpkg failme\n")
        os.environ["PATH"] = f"{self.stub_dir}:{self._old.get('PATH', '')}"

    def _restore(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _desktop(self, directory, filename, body):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        path.write_text("[Desktop Entry]\n" + body)
        return path


class DesktopEntryTests(AppCenterTestCase):
    def test_desktop_parsing_and_shadowing(self):
        sys_dir = self.tmp / "sysapps"
        user_dir = self.tmp / "userapps"
        self._desktop(sys_dir, "org.kde.okular.desktop",
                      "Type=Application\nName=Okular\nComment=Documents\n"
                      "Icon=okular\nExec=okular %F\nCategories=Office;\n")
        self._desktop(sys_dir, "hidden.desktop",
                      "Type=Application\nName=Hidden\nNoDisplay=true\nExec=x\n")
        self._desktop(sys_dir, "link.desktop",
                      "Type=Link\nName=Link\nURL=https://example.com\n")
        self._desktop(user_dir, "org.kde.okular.desktop",
                      "Type=Application\nName=Okular (mine)\nExec=okular %F\n")
        entries = {e["id"]: e for e in ac.desktop_entries([sys_dir, user_dir])}
        self.assertEqual(entries["org.kde.okular"]["name"], "Okular (mine)")
        self.assertNotIn("hidden", entries)
        self.assertNotIn("link", entries)


class AptCatalogTests(AppCenterTestCase):
    def test_search_and_show(self):
        names = ac.apt_search("oku")
        self.assertEqual(names, ["okular"])
        info = ac.apt_show("okular")
        self.assertEqual(info["version"], "1.2.3")
        self.assertEqual(info["maintainer"], "Example Dev <dev@example.com>")
        self.assertEqual(info["installed_size_kb"], 2048)
        self.assertEqual(info["compatibility"], ac.LABEL_NOT_TESTED)
        self.assertTrue(info["installed"])  # dpkg-query stub lists okular

    def test_show_foreign_arch_unsupported(self):
        info = ac.apt_show("foreignpkg")
        self.assertEqual(info["compatibility"], ac.LABEL_UNSUPPORTED)

    def test_apt_updates_parsing(self):
        updates, err = ac.apt_updates()
        self.assertIsNone(err)
        self.assertEqual(len(updates), 2)
        self.assertEqual(updates[0]["name"], "okular")
        self.assertEqual(updates[0]["suite"], "stable")
        self.assertEqual(updates[0]["version"], "24.08")
        self.assertEqual(updates[0]["arch"], "amd64")

    def test_invalid_identifiers_refused(self):
        for bad in ("../evil", "pkg;rm -rf /", "UPPER", "a b", "", "-x"):
            with self.assertRaises(ac.AppCenterError):
                ac.validate_package_name(bad)
        with self.assertRaises(ac.AppCenterError):
            ac.validate_package_name("okular;id", ac.FLATPAK)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root")
    def test_apt_install_requires_admin_and_confirmation(self):
        with self.assertRaises(ac.ConfirmationRequired):
            ac.apt_install("okular")
        with self.assertRaises(ac.AppCenterError) as ctx:
            ac.apt_install("okular", confirm=True)
        self.assertIn("administrator", str(ctx.exception))


class SearchTests(AppCenterTestCase):
    def test_search_apt_and_flatpak(self):
        result = ac.search_catalog("oku", sources=("apt", "flatpak"))
        ids = {r["id"] for r in result["results"]}
        self.assertIn("okular", ids)
        self.assertIn("org.kde.okular", ids)
        self.assertFalse(result["stale"])

    def test_flatpak_permissions(self):
        text = ac.flatpak_permissions("org.kde.okular")
        self.assertIn("sockets=", text)

    def test_cache_fallback_stale(self):
        first = ac.search_catalog("oku", sources=("apt",))
        self.assertTrue(first["results"])
        # Break apt-cache, then search again -> cache serves, labelled stale.
        (self.stub_dir / "apt-cache").write_text(
            "#!/usr/bin/env python3\nimport sys; print('boom', file=sys.stderr); sys.exit(9)\n")
        (self.stub_dir / "apt-cache").chmod(0o755)
        second = ac.search_catalog("oku", sources=("apt",))
        self.assertTrue(second["stale"])
        self.assertTrue(second["results"])


class IncludedTests(AppCenterTestCase):
    def test_verified_only_for_iso_listed(self):
        lists_dir = self.tmp / "lists"
        lists_dir.mkdir()
        (lists_dir / "packages.trixie.list").write_text(
            "# comment\nokular\nlinux-image-amd64\n")
        apps_dir = self.tmp / "apps"
        self._desktop(apps_dir, "okular.desktop",
                      "Type=Application\nName=Okular\nExec=okular\n")
        self._desktop(apps_dir, "other.desktop",
                      "Type=Application\nName=Other\nExec=other\n")
        orig = ac.desktop_entries
        ac.desktop_entries = lambda dirs=None: orig([apps_dir])
        self.addCleanup(setattr, ac, "desktop_entries", orig)
        included = ac.included_apps(suite="trixie", lists_dir=str(lists_dir))
        ids = [a["id"] for a in included]
        self.assertEqual(ids, ["okular"])
        self.assertEqual(included[0]["compatibility"], ac.LABEL_VERIFIED)
        self.assertEqual(included[0]["version"], "24.08")  # dpkg stub


class TransactionTests(AppCenterTestCase):
    def test_lock_blocks_and_recovers_stale(self):
        with ac.TransactionLock():
            with self.assertRaises(ac.TransactionBusy):
                with ac.TransactionLock():
                    pass
        # Stale lock from a dead pid is reclaimed.
        lock = ac.lock_path()
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("999999\n")
        with ac.TransactionLock():
            self.assertEqual(lock.read_text().strip(), str(os.getpid()))

    def test_history_records_success_and_failure(self):
        ac.flatpak_install("org.kde.okular", confirm=True)
        with self.assertRaises(Exception):
            ac.flatpak_remove("org.example.missing", confirm=True)
        rows = ac.read_history()
        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(rows[-2]["result"], "success")
        self.assertEqual(rows[-1]["result"], "failed")

    def test_flatpak_remove_requires_confirmation(self):
        ac.flatpak_install("org.kde.okular", confirm=True)
        with self.assertRaises(ac.ConfirmationRequired):
            ac.flatpak_remove("org.kde.okular")
        apps = {a["id"] for a in ac.compat.flatpak_list()}
        self.assertIn("org.kde.okular", apps)

    def test_stream_cancellation(self):
        cancel = threading.Event()
        timer = threading.Timer(0.3, cancel.set)
        timer.start()
        try:
            with self.assertRaises(ac.CancelledError):
                ac._run_stream(
                    [sys.executable, "-c",
                     "import time; print('working', flush=True); time.sleep(30)"],
                    cancel_event=cancel)
        finally:
            timer.cancel()


class RepositoryTests(AppCenterTestCase):
    def setUp(self):
        super().setUp()
        self.apt_root = self.tmp / "apt"
        (self.apt_root / "sources.list.d").mkdir(parents=True)
        (self.apt_root / "sources.list").write_text(
            "deb http://deb.debian.org/debian trixie main contrib\n"
            "# deb http://deb.debian.org/debian trixie-updates main\n")
        (self.apt_root / "sources.list.d" / "extra.sources").write_text(
            "Types: deb\n"
            "URIs: https://example.com/debian\n"
            "Suites: stable\n"
            "Components: main\n"
            "Signed-By: /usr/share/keyrings/example.gpg\n"
            "Enabled: no\n")
        self._orig_root = ac._require_root_for
        ac._require_root_for = lambda what: None
        self.addCleanup(setattr, ac, "_require_root_for", self._orig_root)

    def test_list_parse(self):
        repos = ac.list_repositories(str(self.apt_root))
        by_key = {(r["uri"], r["suite"]): r for r in repos}
        self.assertTrue(
            by_key[("http://deb.debian.org/debian", "trixie")]["enabled"])
        self.assertFalse(
            by_key[("http://deb.debian.org/debian",
                    "trixie-updates")]["enabled"])
        disabled = [r for r in repos if not r["enabled"]]
        self.assertEqual(len(disabled), 2)  # commented line + deb822 Enabled: no
        deb822 = by_key[("https://example.com/debian", "stable")]
        self.assertEqual(deb822["kind"], "deb822")
        self.assertEqual(deb822["signed_by"],
                         "/usr/share/keyrings/example.gpg")

    def test_toggle_deb822_and_oneline(self):
        ac.set_repo_by_uri("https://example.com/debian", "stable", True,
                           apt_root=str(self.apt_root), confirm=True)
        text = (self.apt_root / "sources.list.d" / "extra.sources").read_text()
        self.assertIn("Enabled: yes", text)

        ac.set_repo_by_uri("http://deb.debian.org/debian", "trixie-updates",
                           True, apt_root=str(self.apt_root), confirm=True)
        text = (self.apt_root / "sources.list").read_text()
        self.assertIn("\ndeb http://deb.debian.org/debian trixie-updates",
                      "\n" + text)

    def test_add_repository_validation_and_lifecycle(self):
        with self.assertRaises(ac.AppCenterError):
            ac.add_repository("mine", "http://example.com/debian", "stable",
                              ["main"], apt_root=str(self.apt_root),
                              confirm=True)
        with self.assertRaises(ac.AppCenterError):
            ac.add_repository("Bad_Name", "https://example.com/debian",
                              "stable", ["main"],
                              apt_root=str(self.apt_root), confirm=True)
        with self.assertRaises(ac.ConfirmationRequired):
            ac.add_repository("mine", "https://example.com/debian", "stable",
                              ["main"], apt_root=str(self.apt_root))
        result = ac.add_repository("mine", "https://example.com/debian",
                                   "stable", ["main"],
                                   apt_root=str(self.apt_root), confirm=True)
        content = Path(result["file"]).read_text()
        self.assertIn("deb https://example.com/debian stable main", content)
        with self.assertRaises(ac.AppCenterError):
            ac.add_repository("mine", "https://example.com/debian", "stable",
                              ["main"], apt_root=str(self.apt_root),
                              confirm=True)
        ac.remove_repository("mine", apt_root=str(self.apt_root), confirm=True)
        self.assertFalse(Path(result["file"]).exists())
        with self.assertRaises(ac.AppCenterError):
            ac.remove_repository("sources", apt_root=str(self.apt_root),
                                 confirm=True)


@unittest.skipUnless(shutil.which("dpkg-deb"), "dpkg-deb not available")
class DebFileTests(AppCenterTestCase):
    def test_local_deb_details_and_guard(self):
        pkg = self.tmp / "pkg" / "DEBIAN"
        pkg.mkdir(parents=True)
        (pkg / "control").write_text(
            "Package: dayo-test\nVersion: 2.0\nArchitecture: all\n"
            "Maintainer: T <t@example.com>\nDescription: test\n")
        deb = self.tmp / "test.deb"
        subprocess.run(["dpkg-deb", "--build", str(pkg.parent), str(deb)],
                       check=True, capture_output=True)
        info = ac.compat.deb_info(str(deb))
        self.assertEqual(info["package"], "dayo-test")
        # Install path refuses unconfirmed, then (non-root) refuses w/o admin.
        with self.assertRaises(ac.ConfirmationRequired):
            ac.install_deb_file(str(deb))
        if not (hasattr(os, "geteuid") and os.geteuid() == 0):
            with self.assertRaises(Exception):
                ac.install_deb_file(str(deb), confirm=True)
            rows = ac.read_history()
            self.assertEqual(rows[-1]["result"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
