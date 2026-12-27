"""Tests for the shipped Calamares installer configuration.

Validates that every YAML config parses, that the exec sequence ends with
the liveuser-removal step before unmount, that the removal script exists in
the package payload, and that the per-distro package lists are in sync
(modulo the documented kernel/firmware name differences).
"""

import importlib.util
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # repo root
LIVE_PKG = ROOT / "packages" / "dayoos-live"
CALAMARES = LIVE_PKG / "etc" / "calamares"

yaml = None
if importlib.util.find_spec("yaml") is not None:
    import yaml  # noqa: F401


def load_yaml(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    # Calamares configs conventionally start with a document marker.
    return yaml.safe_load(text)


@unittest.skipUnless(yaml is not None, "PyYAML not available")
class CalamaresConfigTests(unittest.TestCase):
    def test_all_configs_parse(self):
        confs = sorted(CALAMARES.rglob("*.conf"))
        self.assertTrue(confs)
        for conf in confs:
            with self.subTest(conf=conf.name):
                data = load_yaml(conf)
                self.assertIsInstance(data, dict)

    def test_settings_sequence_and_branding(self):
        settings = load_yaml(CALAMARES / "settings.conf")
        self.assertEqual(settings["branding"], "dayoos")
        exec_seq = settings["sequence"][1]["exec"]
        # liveuser removal runs in the target, before unmount.
        self.assertLess(exec_seq.index("shellprocess"),
                        exec_seq.index("umount"))
        self.assertIn("partition", exec_seq)
        self.assertIn("bootloader", exec_seq)

    def test_shellprocess_points_at_shipped_script(self):
        conf = load_yaml(CALAMARES / "modules" / "shellprocess.conf")
        self.assertFalse(conf["dontChroot"])
        script_rel = conf["script"][0].lstrip("/")
        shipped = LIVE_PKG / script_rel
        self.assertTrue(shipped.is_file(), f"missing payload: {shipped}")
        self.assertTrue(os.access(shipped, os.X_OK))

    def test_remove_liveuser_script_content(self):
        script = (LIVE_PKG / "usr/lib/dayoos/remove-liveuser.sh").read_text()
        self.assertIn("/etc/sudoers.d/liveuser", script)
        self.assertIn("userdel", script)
        self.assertIn("liveuser", script)

    def test_users_module_creates_admin_and_no_liveuser(self):
        users = load_yaml(CALAMARES / "modules" / "users.conf")
        groups = {g["name"] for g in users["defaultGroups"]}
        self.assertIn("sudo", groups)
        self.assertFalse(users["doAutologin"])


class PackageListTests(unittest.TestCase):
    def entries(self, suite):
        path = ROOT / "build" / f"packages.{suite}.list"
        self.assertTrue(path.is_file(), f"missing {path}")
        out = []
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(line)
        return out

    def test_lists_in_sync_modulo_documented_differences(self):
        trixie = set(self.entries("trixie"))
        resolute = set(self.entries("resolute"))
        allowed = {
            "linux-image-amd64", "linux-image-generic",
            "firmware-linux-free", "firmware-misc-nonfree", "linux-firmware",
        }
        self.assertLessEqual(trixie ^ resolute, allowed)
        # Phase 8 additions present in both.
        for pkg in ("plasma-discover", "plasma-systemmonitor",
                    "dayoos-backup", "calamares"):
            self.assertIn(pkg, trixie)
            self.assertIn(pkg, resolute)

    def test_resolute_uses_ubuntu_names(self):
        resolute = self.entries("resolute")
        self.assertIn("linux-image-generic", resolute)
        self.assertNotIn("linux-image-amd64", resolute)
        self.assertIn("linux-firmware", resolute)


if __name__ == "__main__":
    unittest.main(verbosity=2)
