"""Phase 15 system-integration & QA tests.

These tests verify the Dayo components fit together as one system:
shared APIs resolve, packaging is consistent (lists ↔ packages ↔
build strip-regex ↔ debian/install ↔ desktop entries ↔ polkit),
no dangerous execution patterns or hardcoded credentials exist in
shipped code, hooks are syntactically valid, and docs links
resolve. They complement the per-package unit suites (206 tests)
with cross-component regression coverage.
"""

import ast
import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ROOT / "packages"
ENGINE_PKGS = ["dayoos-backup", "dayoos-compat", "dayoos-appcenter",
               "dayoos-devices", "dayoos-installer", "dayoos-updates",
               "dayoos-performance", "dayoos-security"]
ALL_PKGS = sorted(p.name for p in PACKAGES.glob("dayoos-*"))


def dist_packages(pkg):
    return PACKAGES / pkg / "usr" / "lib" / "python3" / "dist-packages"


def engine_defs(module):
    """All top-level names (functions, classes, constants) of an engine."""
    for pkg in ENGINE_PKGS:
        path = dist_packages(pkg) / module / "engine.py"
        if path.is_file():
            tree = ast.parse(path.read_text(errors="ignore"))
            names = set()
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                     ast.ClassDef)):
                    names.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            names.add(t.id)
                elif isinstance(node, ast.AnnAssign) and \
                        isinstance(node.target, ast.Name):
                    names.add(node.target.id)
            return names
    raise AssertionError(f"engine module not found: {module}")


class CrossApiTests(unittest.TestCase):
    def test_all_engines_import_together(self):
        for pkg in ENGINE_PKGS:
            sys.path.insert(0, str(dist_packages(pkg)))
        modules = {}
        for mod in ("dayo_backup", "dayo_compat", "dayo_appcenter",
                    "dayo_devices", "dayo_installer", "dayo_updates",
                    "dayo_perf", "dayo_security"):
            __import__(f"{mod}.engine")
            modules[mod] = sys.modules[f"{mod}.engine"]
        self.assertEqual(len(modules), 8)

    def test_cross_api_symbols_exist(self):
        expectations = {
            "dayo_appcenter": ["apt_updates", "all_updates",
                               "apt_install", "apt_remove",
                               "apt_upgrade", "flatpak_update",
                               "flatpak_repair", "apt_search",
                               "apt_show", "list_repositories",
                               "set_repo_by_uri", "record_history",
                               "read_history", "lock_path",
                               "AppCenterError"],
            "dayo_backup": ["create_backup", "BackupError"],
            "dayo_compat": ["windows_status", "android_status",
                            "macos_status", "runtime_updates",
                            "CompatError"],
            "dayo_devices": ["gpus", "cpu_info", "memory_info",
                             "storage_devices", "network_interfaces",
                             "smart_health", "DeviceError"],
            "dayo_updates": ["check_updates", "overview",
                             "UpdateError"],
            "dayo_perf": ["overview", "diagnose", "apply_optimization",
                          "revert_optimization", "PerfError"],
            "dayo_security": ["assess", "overview", "firewall_status",
                              "security_updates", "SecurityError"],
            "dayo_installer": ["InstallerError", "ConfirmationRequired"],
        }
        for module, symbols in expectations.items():
            defs = engine_defs(module)
            for symbol in symbols:
                self.assertIn(symbol, defs, f"{module}.{symbol} missing")

    def test_gui_cli_engine_symbols(self):
        problems = []
        for pkg in PACKAGES.glob("dayoos-*"):
            bin_dir = pkg / "usr" / "bin"
            if not bin_dir.is_dir():
                continue
            for binary in bin_dir.iterdir():
                if not binary.is_file():
                    continue
                src = binary.read_text(errors="ignore")
                aliases = {}
                for m in re.finditer(r"from (dayo_\w+) import engine "
                                     r"as (\w+)", src):
                    aliases[m.group(2)] = m.group(1)
                for m in re.finditer(r"import (dayo_\w+)\.engine as "
                                     r"(\w+)", src):
                    aliases[m.group(2)] = m.group(1)
                for alias, module in aliases.items():
                    try:
                        defs = engine_defs(module)
                    except AssertionError:
                        continue
                    used = set(re.findall(rf"\b{alias}\.(\w+)", src))
                    missing = {u for u in used
                               if u not in defs and not u.startswith("_")}
                    if missing:
                        problems.append(
                            f"{binary.name}: {alias}.{sorted(missing)}")
        self.assertEqual(problems, [])

    def test_security_updates_with_real_siblings(self):
        for pkg in ENGINE_PKGS:
            path = str(dist_packages(pkg))
            if path not in sys.path:
                sys.path.insert(0, path)
        from dayo_security import engine as sec
        result = sec.security_updates()
        self.assertIn("state", result)
        self.assertIn("detail", result)
        self.assertIn(result["state"], {
            sec.ENABLED, sec.DISABLED, sec.UNSUPPORTED, sec.UNKNOWN,
            sec.DEGRADED, sec.WARNING, sec.ATTENTION})

    def test_perf_overview_with_siblings(self):
        for pkg in ENGINE_PKGS:
            path = str(dist_packages(pkg))
            if path not in sys.path:
                sys.path.insert(0, path)
        from dayo_perf import engine as perf
        ov = perf.overview()
        for key in ("cpu_info", "memory", "load", "cpu_freq",
                    "temperatures", "battery", "gpus", "profile"):
            self.assertIn(key, ov)


class PackagingConsistencyTests(unittest.TestCase):
    def test_lists_match_package_dirs(self):
        dirs = set(ALL_PKGS)
        for suite in ("trixie", "resolute"):
            listed = {line.strip() for line in
                      (ROOT / "build" / f"packages.{suite}.list")
                      .read_text().splitlines()
                      if line.strip().startswith("dayoos-")}
            self.assertEqual(listed, dirs, suite)

    def test_build_strip_regex_covers_lists(self):
        build_sh = (ROOT / "build" / "build.sh").read_text()
        m = re.search(r"dayoos-\(([^)]+)\)", build_sh)
        self.assertIsNotNone(m, "strip regex not found in build.sh")
        covered = {"dayoos-" + part for part in m.group(1).split("|")}
        for suite in ("trixie", "resolute"):
            listed = {line.strip() for line in
                      (ROOT / "build" / f"packages.{suite}.list")
                      .read_text().splitlines()
                      if line.strip().startswith("dayoos-")}
            self.assertTrue(listed <= covered,
                            f"{suite} entries missing from strip "
                            f"regex: {listed - covered}")

    def test_debian_install_sources_exist(self):
        missing = []
        for pkg in ALL_PKGS:
            inst = PACKAGES / pkg / "debian" / "install"
            if not inst.is_file():
                # Meta-packages (dayoos-base/-desktop) ship no payload.
                control = (PACKAGES / pkg / "debian" / "control")
                self.assertTrue(control.is_file(), pkg)
                continue
            for line in inst.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                src = line.split()[0]
                if not (PACKAGES / pkg / src).exists():
                    missing.append(f"{pkg}: {src}")
        self.assertEqual(missing, [])

    def test_desktop_entries_resolve(self):
        problems = []
        for desktop in PACKAGES.glob("*/usr/share/applications/*.desktop"):
            pkg_root = desktop.parents[3]
            text = desktop.read_text(errors="ignore")
            exec_line = next((l for l in text.splitlines()
                              if l.startswith("Exec=")), "")
            exe = exec_line.split("=", 1)[1].split()[0] \
                if "=" in exec_line else ""
            if exe and not (pkg_root / "usr" / "bin" / exe).is_file():
                problems.append(f"{desktop.name}: Exec {exe} missing")
            icon_line = next((l for l in text.splitlines()
                              if l.startswith("Icon=")), "")
            if "=" in icon_line:
                icon = icon_line.split("=", 1)[1].strip()
                hits = list(pkg_root.rglob(f"icons/**/{icon}.*")) + \
                    list(pkg_root.rglob(f"icons/**/{icon}"))
                if not hits:
                    problems.append(f"{desktop.name}: Icon {icon} "
                                    "unresolved")
        self.assertEqual(problems, [])

    def test_polkit_xml_valid(self):
        policies = list(PACKAGES.glob(
            "*/usr/share/polkit-1/actions/*.policy"))
        self.assertTrue(policies)
        for policy in policies:
            ET.parse(policy)  # raises on malformed XML

    def test_binary_names_unique(self):
        seen = {}
        dups = []
        for pkg in PACKAGES.glob("dayoos-*"):
            bin_dir = pkg / "usr" / "bin"
            if not bin_dir.is_dir():
                continue
            for binary in bin_dir.iterdir():
                if binary.is_file():
                    if binary.name in seen:
                        dups.append(binary.name)
                    seen[binary.name] = pkg.name
        self.assertEqual(dups, [])

    def test_systemd_units_exec_resolve(self):
        shipped = set()
        for pkg in PACKAGES.glob("dayoos-*"):
            for base in (pkg / "usr" / "bin", pkg / "usr" / "lib"):
                if base.is_dir():
                    for f in base.rglob("*"):
                        if f.is_file():
                            shipped.add(f.name)
        for unit in PACKAGES.glob("*/usr/lib/systemd/**/*.service"):
            for line in unit.read_text(errors="ignore").splitlines():
                if line.startswith("ExecStart="):
                    target = line.split("=", 1)[1].split()[0]
                    self.assertIn(Path(target).name, shipped,
                                  f"{unit}: {target} not shipped")

    def test_versions_consistent(self):
        version = (ROOT / "VERSION").read_text().strip()
        self.assertTrue(version)
        for pkg in ALL_PKGS:
            changelog = PACKAGES / pkg / "debian" / "changelog"
            if changelog.is_file():
                first = changelog.read_text().splitlines()[0]
                self.assertIn(version.split(".")[0], first,
                              f"{pkg} changelog mismatch: {first}")


class SecuritySweepTests(unittest.TestCase):
    def _shipped_sources(self):
        for pkg in PACKAGES.glob("dayoos-*"):
            for base in (pkg / "usr",):
                for f in base.rglob("*"):
                    if f.is_file() and f.suffix in (".py", "") and \
                            "dist-packages" in str(f) or \
                            (f.parent.name == "bin" and f.is_file()):
                        yield f
        for f in (ROOT / "tools").rglob("*.py"):
            yield f
        for f in (ROOT / "build").rglob("*.sh"):
            yield f
        yield ROOT / "build-iso.sh"

    def test_no_dangerous_execution_patterns(self):
        patterns = {
            "shell=True": re.compile(r"shell\s*=\s*True"),
            "os.system": re.compile(r"os\.system\s*\("),
            "os.popen": re.compile(r"os\.popen\s*\("),
            "eval": re.compile(r"(?<![\w.])eval\s*\("),
            "exec": re.compile(r"(?<![\w.])exec\s*\("),
            "pickle.load": re.compile(r"pickle\.loads?\s*\("),
        }
        hits = []
        for f in self._shipped_sources():
            if "tests" in f.parts:
                continue
            try:
                text = f.read_text(errors="ignore")
            except OSError:
                continue
            if f.suffix == ".sh" or f.name.endswith(".sh"):
                continue  # shell scripts legitimately use system cmds
            for label, pattern in patterns.items():
                if pattern.search(text):
                    hits.append(f"{f.relative_to(ROOT)}: {label}")
        self.assertEqual(hits, [])

    def test_no_hardcoded_credentials(self):
        pattern = re.compile(
            r"(?i)\b(password|passwd|secret|api[_-]?key)\s*=\s*"
            r"['\"][^'\"]{4,}['\"]")
        hits = []
        for f in self._shipped_sources():
            if "tests" in f.parts or f.suffix == ".sh":
                continue
            try:
                text = f.read_text(errors="ignore")
            except OSError:
                continue
            for m in pattern.finditer(text):
                snippet = m.group(0)
                if any(word in snippet.lower() for word in
                       ("redact", "example", "placeholder", "none",
                        "test", "fake", "your-", "your_")):
                    continue
                hits.append(f"{f.relative_to(ROOT)}: {snippet[:60]}")
        self.assertEqual(hits, [])


class ShellAndDocsTests(unittest.TestCase):
    def test_hooks_syntax(self):
        for hook in sorted((ROOT / "build" / "hooks").glob("*.sh")):
            result = subprocess.run(["bash", "-n", str(hook)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0,
                             f"{hook.name}: {result.stderr}")

    def test_doc_links_resolve(self):
        bad = []
        docs = [ROOT / "README.md"] + list((ROOT / "docs").glob("*.md"))
        for md in docs:
            for link in re.findall(r"\]\(([^)]+)\)",
                                   md.read_text(errors="ignore")):
                if link.startswith(("http", "#", "mailto:")):
                    continue
                target = link.split("#")[0]
                if target and not (md.parent / target).exists():
                    bad.append(f"{md.name}: {link}")
        self.assertEqual(bad, [])

    def test_all_packages_have_debian_control(self):
        for pkg in ALL_PKGS:
            self.assertTrue((PACKAGES / pkg / "debian"
                             / "control").is_file(), pkg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
