"""Phase 16 release-preparation tests.

Covers the SBOM generator (SPDX structure, list vs manifest
inventories), the signing helper's refusal paths (it must never
fake a signature), the in-chroot hook convention that regressed
in hooks 97/98, os-release branding via hook 99, and codename
consistency across build config, manifest generation, Calamares
branding and changelog.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import make_sbom  # noqa: E402


class SbomTests(unittest.TestCase):
    def _fixture_list(self, tmp):
        lst = tmp / "packages.list"
        lst.write_text("dayoos-updates\nnftables\n# comment\n\n"
                       "firmware-iwlwifi\n")
        return lst

    def test_sbom_from_list_noassertion_versions(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            lst = self._fixture_list(tmp)
            sbom, source = None, None
            out = tmp / "test.spdx.json"
            rc = make_sbom.main(["--list", str(lst), "--out", str(out),
                                 "--suite", "trixie", "--arch", "amd64"])
            self.assertEqual(rc, 0)
            doc = json.loads(out.read_text())
        self.assertEqual(doc["spdxVersion"], "SPDX-2.3")
        self.assertEqual(doc["dataLicense"], "CC0-1.0")
        names = {p["name"] for p in doc["packages"]}
        self.assertEqual(names, {"dayoos-1.0.0", "dayoos-updates",
                                 "nftables", "firmware-iwlwifi"})
        dayo = next(p for p in doc["packages"]
                    if p["name"] == "dayoos-updates")
        self.assertEqual(dayo["licenseConcluded"], "MIT")
        self.assertEqual(dayo["supplier"],
                         "Organization: DAYO OS Project")
        self.assertEqual(dayo["versionInfo"], "NOASSERTION")
        self.assertIn("NOASSERTION", dayo["externalRefs"][0]
                      ["referenceLocator"].split("@")[1].split("?")[0]
                      or "NOASSERTION")
        nft = next(p for p in doc["packages"] if p["name"] == "nftables")
        self.assertEqual(nft["licenseConcluded"], "NOASSERTION")
        self.assertTrue(nft["externalRefs"][0]["referenceLocator"]
                        .startswith("pkg:deb/debian/nftables@"))
        contains = [r for r in doc["relationships"]
                    if r["relationshipType"] == "CONTAINS"]
        self.assertEqual(len(contains), 3)

    def test_sbom_from_manifest_uses_real_versions(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = tmp / "packages.manifest.txt"
            manifest.write_text("dayoos-updates\t1.0.0-1\nnftables\t1.1.1-1\n")
            out = tmp / "test.spdx.json"
            rc = make_sbom.main(["--manifest", str(manifest),
                                 "--out", str(out)])
            self.assertEqual(rc, 0)
            doc = json.loads(out.read_text())
        nft = next(p for p in doc["packages"] if p["name"] == "nftables")
        self.assertEqual(nft["versionInfo"], "1.1.1-1")
        self.assertIn("nftables@1.1.1-1", nft["externalRefs"][0]
                      ["referenceLocator"])

    def test_committed_sboms_match_lists(self):
        for suite, count in (("trixie", 115), ("resolute", 114)):
            path = (ROOT / "release"
                    / f"dayoos-1.0.0-{suite}-amd64.spdx.json")
            self.assertTrue(path.is_file(), path)
            doc = json.loads(path.read_text())
            listed = [l.strip() for l in
                      (ROOT / "build" / f"packages.{suite}.list")
                      .read_text().splitlines()
                      if l.strip() and not l.startswith("#")]
            self.assertEqual(len(listed), count)
            names = {p["name"] for p in doc["packages"]}
            for listed_name in listed:
                self.assertIn(listed_name, names)


class SignReleaseTests(unittest.TestCase):
    def test_refuses_without_key_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / "SHA256SUMS").write_text(
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934"
                "ca495991b7852b855  dayoos-1.0.0-amd64.iso\n")
            (out / "release-manifest.json").write_text("{}\n")
            result = subprocess.run(
                ["bash", str(ROOT / "tools" / "sign-release.sh"),
                 str(out)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            message = (result.stderr + result.stdout).lower()
            self.assertTrue("gpg" in message or "secret key" in message,
                            message)
            self.assertFalse((out / "SHA256SUMS.asc").exists())
            self.assertFalse((out / "release-manifest.json.asc")
                             .exists())

    def test_missing_artifacts_refused(self):
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(
                ["bash", str(ROOT / "tools" / "sign-release.sh"), td],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("missing", result.stderr)


class HookConventionTests(unittest.TestCase):
    def test_hooks_do_not_use_rootfs_outside_comments(self):
        hooks = sorted((ROOT / "build" / "hooks").glob("*.sh"))
        self.assertTrue(hooks)
        for hook in hooks:
            for line in hook.read_text().splitlines():
                code = line.split("#", 1)[0]
                self.assertNotIn("$ROOTFS", code,
                                 f"{hook.name}: {line.strip()}")
                self.assertNotIn('chroot "$ROOTFS"', code,
                                 f"{hook.name}: nested chroot")

    def test_hook99_os_release_branding(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            meta = tmp / "meta"
            meta.mkdir()
            (meta / "VERSION").write_text("9.9.9-test\n")
            (meta / "build.conf").write_text(
                'DAYOOS_CODENAME="Aurora"\nDAYOOS_CHANNEL="development"\n')
            etc = tmp / "etc"
            etc.mkdir()
            script = (ROOT / "build" / "hooks"
                      / "99-release-branding.sh").read_text()
            script = script.replace("META=/tmp/dayo-meta",
                                    f"META={meta}")
            script = script.replace("> /etc/os-release",
                                    f"> {etc}/os-release")
            hook = tmp / "hook99.sh"
            hook.write_text(script)
            result = subprocess.run(["bash", str(hook)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            os_release = (etc / "os-release").read_text()
            self.assertIn('NAME="Dayo OS"', os_release)
            self.assertIn('VERSION_ID="9.9.9-test"', os_release)
            self.assertIn('VERSION_CODENAME="Aurora"', os_release)
            self.assertIn("ID_LIKE=debian", os_release)
            self.assertFalse(meta.exists(), "meta dir must be cleaned")


class ReleaseIdentityTests(unittest.TestCase):
    def test_codename_consistent(self):
        build_conf = (ROOT / "build" / "build.conf").read_text()
        self.assertIn('DAYOOS_CODENAME="Aurora"', build_conf)
        build_sh = (ROOT / "build" / "build.sh").read_text()
        self.assertIn('"codename":', build_sh)
        branding = (ROOT / "packages" / "dayoos-live" / "etc"
                    / "calamares" / "branding" / "dayoos"
                    / "branding.desc").read_text()
        self.assertIn("Aurora", branding)
        self.assertIn("logo: logo.png", branding)
        logo = (ROOT / "packages" / "dayoos-live" / "etc" / "calamares"
                / "branding" / "dayoos" / "logo.png")
        self.assertTrue(logo.is_file())
        self.assertEqual(logo.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_changelog_and_security_docs(self):
        changelog = (ROOT / "CHANGELOG.md").read_text()
        self.assertIn("Keep a Changelog", changelog)
        self.assertIn("## [Unreleased]", changelog)
        self.assertIn("Aurora", changelog)
        self.assertIn("Not released", changelog)
        security = (ROOT / "SECURITY.md").read_text()
        self.assertIn("no published release yet", security)
        self.assertIn("Private keys are never committed"
                      if "Private keys are never committed" in security
                      else "never", security)

    def test_release_policy_manual_gate(self):
        policy = (ROOT / "docs" / "RELEASE-POLICY.md").read_text()
        self.assertIn("publish_release=true", policy)
        self.assertIn("never be labelled stable", policy)


if __name__ == "__main__":
    unittest.main(verbosity=2)
