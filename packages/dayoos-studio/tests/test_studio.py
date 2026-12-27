"""Phase 28 tests — Dayo Development Studio & Visual App Builder.

Pure stdlib + the in-repo Phase 20 SDK: real template
creation (SDK + visual), designer model/codegen with
manual-edit protection, confined workspace, build/test/
run delegation (real compileall + console run), real
dpkg-deb packaging when available, safe git (fake runner
+ real refusal paths), extension manifests, local AI
assistance, and shipped-file invariants. GUI is
compile-checked (no PyQt6/display in the sandbox).
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG / "usr/lib/python3"
                        / "dist-packages"))

_TMP = tempfile.mkdtemp(prefix="dayo-studio-test-")
os.environ.setdefault("HOME", _TMP)
os.environ["DAYO_STUDIO_HOME"] = str(Path(_TMP)
                                     / ".cfg")
os.environ["DAYO_STUDIO_DATA"] = str(Path(_TMP)
                                     / ".data")

from dayo_studio import (aiassist, audit, buildrun,  # noqa: E402
                         config as _cfg, designer, deps,
                         editor, engine, extensions,
                         gitops, packaging as _pkg,
                         sdkaccess, workspace)

SDK_OK = sdkaccess.available()
HAS_DEB = shutil.which("dpkg-deb") is not None


def make_project(root, kind="cli", **manifest):
    root = Path(root)
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "resources").mkdir(exist_ok=True)
    (root / "resources" / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" ' 
        'viewBox="0 0 64 64"><circle ' 
        'cx="32" cy="32" r="10"/></svg>')
    data = {
        "app_id": "org.dayostudio.TestApp",
        "name": "Test App", "version": "1.0.0",
        "developer": {"name": "T", "email": "t@e.x"},
        "summary": "s", "description_long": "d",
        "license": "MIT", "categories": ["Utility"],
        "icon": "resources/icon.svg",
        "entry_point": "src/main.py", "kind": kind,
        "architectures": ["x86_64"],
        "runtime": {"python3": ">=3.11"},
        "dependencies": [],
        "permissions": ["notifications"],
    }
    data.update(manifest)
    (root / "dayo.json").write_text(json.dumps(data))
    (root / "src" / "main.py").write_text(
        'print("hello from test app")\n')
    return root


class ConfigAuditTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_default_state_and_roundtrip(self):
        path = self.dir / "studio.json"
        state = _cfg.load_state(path)
        self.assertEqual(state["recent_projects"], [])
        state["recent_projects"] = ["/x"]
        _cfg.save_state(state, path)
        self.assertEqual(_cfg.load_state(path)
                         ["recent_projects"], ["/x"])

    def test_corrupt_config_raises(self):
        path = self.dir / "studio.json"
        path.write_text("{nope")
        with self.assertRaises(_cfg.ConfigError):
            _cfg.load_state(path)

    def test_remember_dedupes(self):
        state = _cfg.default_state()
        state["recent_projects"] = ["/a", "/b"]
        target = self.dir / "studio.json"
        orig = _cfg.config_path
        _cfg.config_path = lambda: target  # monkeypatch
        try:
            _cfg.remember_project("/b", state)
            state2 = _cfg.load_state(target)
        finally:
            _cfg.config_path = orig
        self.assertEqual(state2["recent_projects"][0],
                         "/b")
        self.assertEqual(len(state2["recent_projects"]),
                         2)

    def test_audit_scrubs_secrets(self):
        audit.record("x.test", "token=abc123",
                     token="should-not-appear")
        rows = audit.read(5)
        joined = json.dumps(rows)
        self.assertNotIn("abc123", joined)
        self.assertNotIn("should-not-appear", joined)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.proj = make_project(self.dir / "proj")

    def test_load_manifest(self):
        info = workspace.load_manifest(self.proj)
        self.assertTrue(info["is_dayo_project"])
        self.assertEqual(info["manifest"]["name"],
                         "Test App")
        plain = self.dir / "plain"
        plain.mkdir()
        info2 = workspace.load_manifest(plain)
        self.assertFalse(info2["is_dayo_project"])

    def test_tree_excludes_vcs_and_caches(self):
        (self.proj / ".git").mkdir()
        (self.proj / ".git" / "config").write_text("x")
        (self.proj / "__pycache__").mkdir()
        (self.proj / "__pycache__" / "m.pyc") \
            .write_bytes(b"x")
        tree = workspace.file_tree(self.proj)
        paths = [e["path"] for e in tree["entries"]]
        self.assertIn("src/main.py", paths)
        self.assertNotIn(".git/config", paths)
        self.assertFalse(any("__pycache__" in p
                             for p in paths))

    def test_confined_read_write(self):
        workspace.write_file(self.proj, "src/a.py",
                             "x = 1\n")
        got = workspace.read_file(self.proj, "src/a.py")
        self.assertEqual(got["content"], "x = 1\n")
        with self.assertRaises(
                workspace.WorkspaceError):
            workspace.read_file(self.proj, "../secret")
        with self.assertRaises(
                workspace.WorkspaceError):
            workspace.write_file(self.proj, "../evil",
                                 "x")

    def test_write_no_overwrite(self):
        with self.assertRaises(
                workspace.WorkspaceError):
            workspace.write_file(self.proj,
                                 "src/main.py", "x",
                                 overwrite=False)

    def test_search_and_filter(self):
        workspace.write_file(self.proj, "src/b.py",
                             "needle_here = 1\n")
        workspace.write_file(self.proj, "notes.txt",
                             "needle_here too\n")
        hits = workspace.search_project(
            self.proj, "needle_here")
        self.assertEqual(len(hits["matches"]), 2)
        py_only = workspace.search_project(
            self.proj, "needle_here",
            extensions=["py"])
        self.assertEqual(len(py_only["matches"]), 1)

    def test_missing_project_raises(self):
        with self.assertRaises(
                workspace.WorkspaceError):
            workspace.project_root("/nonexistent-xyz")


class DesignerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.proj = make_project(self.dir / "proj")

    def _sample(self):
        design = designer.new_design("My App", 640, 400)
        design, _ = designer.add_component(
            design, "label", "title", x=10, y=10,
            properties={"text": "Hi"})
        design, _ = designer.add_component(
            design, "button", "go", x=10, y=48,
            properties={"text": "Go"})
        design, _ = designer.add_component(
            design, "panel", "panel1", x=200, y=10)
        design, _ = designer.add_component(
            design, "checkbox", "check1", x=8, y=8,
            parent="panel1",
            properties={"text": "OK", "checked": True})
        return design

    def test_validate_rejects_bad_designs(self):
        good = self._sample()
        bad = json.loads(json.dumps(good))
        bad["format"] = "other"
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)
        bad = json.loads(json.dumps(good))
        bad["version"] = 99
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)
        bad = json.loads(json.dumps(good))
        bad["components"][0]["type"] = "warp-drive"
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)
        bad = json.loads(json.dumps(good))
        bad["components"].append(
            dict(bad["components"][0]))
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)
        bad = json.loads(json.dumps(good))
        bad["components"][0]["parent"] = "ghost"
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)
        bad = json.loads(json.dumps(good))
        bad["components"][0]["width"] = 0
        with self.assertRaises(designer.DesignError):
            designer.validate_design(bad)

    def test_parent_cycle_rejected(self):
        design = designer.new_design("C")
        design, _ = designer.add_component(
            design, "panel", "p1")
        design, _ = designer.add_component(
            design, "panel", "p2", parent="p1")
        # update_component validates, so the cyclic
        # assignment itself is refused
        with self.assertRaises(designer.DesignError):
            designer.update_component(
                design, "p1", parent="p2")

    def test_add_update_remove_reparents(self):
        design = self._sample()
        design = designer.update_component(
            design, "go", x=99,
            properties={"text": "Go!"})
        comp = next(c for c in design["components"]
                    if c["id"] == "go")
        self.assertEqual(comp["x"], 99)
        self.assertEqual(comp["properties"]["text"],
                         "Go!")
        design = designer.remove_component(
            design, "panel1")
        child = next(c for c in design["components"]
                     if c["id"] == "check1")
        self.assertIsNone(child["parent"])

    def test_hierarchy_nesting(self):
        design = self._sample()
        tree = designer.hierarchy(design)
        ids = [n["id"] for n in tree]
        self.assertIn("panel1", ids)
        panel = next(n for n in tree
                     if n["id"] == "panel1")
        self.assertEqual(panel["children"][0]["id"],
                         "check1")

    def test_generate_compiles_and_persists(self):
        design = self._sample()
        designer.save_design(self.proj, design)
        reopened = designer.load_design(self.proj)
        self.assertEqual(reopened, design)
        out = designer.generate_to_project(self.proj)
        src = Path(out["written"]).read_text()
        compile(src, out["file"], "exec")
        self.assertIn("QPushButton", src)
        self.assertIn("self.go", src)
        self.assertIn("self.panel1", src)
        self.assertIn("self.check1 = QCheckBox("
                      "self.panel1)", src)
        # main.py untouched
        self.assertIn("hello from test app",
                      (self.proj / "src/main.py")
                      .read_text())

    def test_manual_edit_conflict_and_force_backup(self):
        design = self._sample()
        designer.save_design(self.proj, design)
        out = designer.generate_to_project(self.proj)
        target = Path(out["written"])
        edited = target.read_text().replace(
            "self.go.setText('Go')",
            "self.go.setText('Go!')")
        target.write_text(edited)
        with self.assertRaises(
                designer.ManualEditConflict):
            designer.generate_to_project(self.proj)
        # refusal left the hand-edited file untouched
        self.assertIn("Go!'", target.read_text())
        forced = designer.generate_to_project(
            self.proj, force=True)
        self.assertTrue(forced["backup"])
        self.assertTrue(Path(forced["backup"])
                        .is_file())
        self.assertTrue(forced["preserved_user_block"])
        final = target.read_text()
        self.assertIn("self.go.setText('Go')", final)
        self.assertIn("Go!'", Path(
            forced["backup"]).read_text())
        compile(final, "ui", "exec")

    def test_generate_requires_src_dir(self):
        bare = self.dir / "bare"
        bare.mkdir()
        with self.assertRaises(designer.DesignError):
            designer.generate_to_project(bare)

    def test_checksum_sidecar_matches(self):
        design = self._sample()
        designer.save_design(self.proj, design)
        out = designer.generate_to_project(self.proj)
        sidecar = json.loads(
            (self.proj / "src"
             / ".dayo-generated.json").read_text())
        self.assertEqual(
            sidecar["files"][out["file"]]["sha256"],
            out["checksum"])


class EditorTests(unittest.TestCase):
    def test_diagnose_ok_and_error(self):
        self.assertTrue(editor.diagnose_python(
            "x = 1\n")["ok"])
        bad = editor.diagnose_python("x = (\n")
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["problems"][0]["line"], 1)

    def test_outline(self):
        src = ("import os\n\nclass Foo:\n"
               "    def method(self):\n        pass\n\n"
               "def top():\n    pass\n")
        items = editor.outline_python(src)["items"]
        kinds = {(i["kind"], i["name"]) for i in items}
        self.assertIn(("class", "Foo"), kinds)
        self.assertIn(("function", "method"), kinds)
        self.assertIn(("import", "os"), kinds)

    def test_format_fallback_honest(self):
        result = editor.format_python("x = 1   \n\n")
        self.assertTrue(result["formatted"]
                        .endswith("\n"))
        self.assertNotIn("   \n", result["formatted"]
                         .splitlines()[0] + "\n"
                         if False else result["formatted"])
        # formatter identity is truthful either way
        self.assertTrue(result["formatter"].startswith(
            ("tidy", "black")))

    def test_compile_check_tree(self):
        root = Path(tempfile.mkdtemp())
        make_project(root)
        (root / "src" / "bad.py").write_text("x = (\n")
        check = editor.compile_check_tree(root)
        self.assertFalse(check["ok"])
        self.assertEqual(check["problems"][0]["path"],
                         "src/bad.py")


class BuildRunTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_detect_build_system(self):
        proj = make_project(self.dir / "p",
                            kind="cli")
        (proj / "Makefile").write_text("all:\n\ttrue\n")
        detect = buildrun.detect_build_system(proj)
        tools = {m["tool"] for m in detect["markers"]}
        self.assertIn("make", tools)

    def test_build_and_run_console(self):
        proj = make_project(self.dir / "p",
                            kind="cli")
        built = buildrun.build(proj)
        self.assertTrue(built.get("built"),
                        built)
        ran = buildrun.run_console(proj, timeout=30)
        self.assertTrue(ran.get("launched"), ran)
        self.assertEqual(ran.get("returncode"), 0)
        self.assertIn("hello from test app",
                      ran.get("output", ""))

    def test_run_gui_headless_refused_honestly(self):
        proj = make_project(self.dir / "p", kind="gui")
        saved = {k: os.environ.pop(k, None) for k in
                 ("DISPLAY", "WAYLAND_DISPLAY")}
        try:
            ran = buildrun.run_console(proj)
        finally:
            for key, value in saved.items():
                if value is not None:
                    os.environ[key] = value
        self.assertFalse(ran.get("launched"))
        self.assertIn("no display", ran["detail"])

    def test_clean_removes_only_artifacts(self):
        proj = make_project(self.dir / "p")
        (proj / "build").mkdir()
        (proj / "build" / "x.o").write_text("x")
        (proj / "src" / "keep.py").write_text("x=1\n")
        result = buildrun.clean(proj)
        self.assertTrue(result["cleaned"])
        self.assertFalse((proj / "build").exists())
        self.assertTrue((proj / "src/keep.py")
                        .is_file())

    def test_test_command_missing_tests(self):
        proj = make_project(self.dir / "p")
        result = buildrun.test(proj)
        self.assertIn("passed", result)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_validate_good_project(self):
        proj = make_project(self.dir / "p")
        report = _pkg.validate_package(proj)
        self.assertTrue(report["valid"], report)
        steps = {s["step"] for s in report["steps"]}
        self.assertIn("sdk-manifest", steps)
        self.assertIn("desktop-entry", steps)

    def test_validate_missing_icon_invalid(self):
        proj = make_project(self.dir / "p",
                            icon="resources/nope.svg")
        report = _pkg.validate_package(proj)
        self.assertFalse(report["valid"])
        self.assertTrue(any("icon" in e
                            for e in report["errors"]))

    def test_unknown_license_warns(self):
        proj = make_project(self.dir / "p",
                            license="MadeUp-1.0")
        report = _pkg.validate_package(proj)
        self.assertTrue(any("license" in w.lower()
                            for w in report["warnings"]),
                        report)

    def test_sbom_counts_declared_deps(self):
        proj = make_project(
            self.dir / "p",
            dependencies=["requests>=2", "psutil"])
        result = _pkg.build_sbom(proj)
        # 2 declared deps + 1 runtime entry, all listed
        self.assertEqual(result["package_count"], 3)
        names = {p["name"] for p in
                 result["sbom"]["packages"]}
        self.assertIn("requests>=2", names)

    @unittest.skipUnless(HAS_DEB, "dpkg-deb absent")
    @unittest.skipUnless(SDK_OK, "dayo_sdk absent")
    def test_real_deb_build(self):
        proj = make_project(self.dir / "p")
        out = self.dir / "out"
        result = _pkg.build_deb(proj, out_dir=out)
        self.assertTrue(result["built"])
        deb = Path(result["result"]["path"])
        self.assertTrue(deb.is_file())
        self.assertTrue(deb.read_bytes()
                        [:8] == b"!<arch>\n")

    @unittest.skipUnless(SDK_OK, "dayo_sdk absent")
    def test_flatpak_appimage_honest_staging(self):
        proj = make_project(self.dir / "p")
        flat = _pkg.build_flatpak_manifest(proj)
        self.assertEqual(flat["built"], "manifest-only")
        app = _pkg.stage_appimage(proj)
        self.assertEqual(app["built"], "staging-only")


class DepsTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_scan_imports_classifies(self):
        proj = make_project(self.dir / "p")
        (proj / "src" / "main.py").write_text(
            "import os\nimport requests\n"
            "from ui_local import thing\n")
        (proj / "src" / "ui_local.py").write_text(
            "thing = 1\n")
        scanned = deps.scan_imports(proj)
        self.assertIn("requests",
                      scanned["third_party"])
        self.assertNotIn("ui_local",
                         scanned["third_party"])
        self.assertNotIn("os", scanned["third_party"])

    def test_undeclared_import_flagged(self):
        proj = make_project(self.dir / "p")
        (proj / "src" / "main.py").write_text(
            "import requests\n")
        report = deps.inspect_dependencies(proj)
        self.assertIn("requests",
                      report["undeclared_imports"])

    @unittest.skipUnless(SDK_OK, "dayo_sdk absent")
    def test_permissions_review_valid_and_bogus(self):
        proj = make_project(
            self.dir / "p",
            permissions=["notifications", "network"])
        review = deps.review_permissions(proj)
        self.assertTrue(review["valid"], review)
        descs = {p["permission"]: p["description"]
                 for p in review["permissions"]}
        self.assertIn("notification",
                      descs["notifications"].lower())
        bad = make_project(self.dir / "q",
                           permissions=["bogus-perm"])
        review2 = deps.review_permissions(bad)
        self.assertFalse(review2["valid"])
        self.assertTrue(review2["errors"])

    def test_license_inventory(self):
        proj = make_project(self.dir / "p")
        (proj / "LICENSE").write_text("MIT\n")
        inv = deps.license_inventory(proj)
        self.assertEqual(inv["declared"], "MIT")
        self.assertIn("LICENSE", inv["license_files"])


class GitTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    @staticmethod
    def _fake(outputs):
        def runner(argv, timeout):
            return outputs.pop(0) if outputs else (0, "", "")
        return runner

    def test_no_push_operation_exists(self):
        self.assertFalse(hasattr(gitops, "push"))
        self.assertFalse(hasattr(gitops, "pull"))
        self.assertFalse(hasattr(gitops, "force_push"))

    def test_status_parses_porcelain(self):
        runner = self._fake([
            (0, "true\n", ""),                     # is_repo
            (0, " M src/main.py\n?? new.txt\n", ""),  # status
        ])
        result = gitops.status(self.dir, runner=runner)
        self.assertTrue(result["is_repo"])
        self.assertEqual(result["count"], 2)
        self.assertFalse(result["clean"])

    def test_init_and_commit_require_confirmation(self):
        with self.assertRaises(gitops.GitError):
            gitops.init_repo(self.dir)
        with self.assertRaises(gitops.GitError):
            gitops.commit(self.dir, "msg")
        with self.assertRaises(gitops.GitError):
            gitops.commit(self.dir, "", confirm=True)

    def test_commit_refuses_token_shaped_message(self):
        with self.assertRaises(gitops.GitError):
            gitops.commit(self.dir,
                          "use ghp_abcdef123456 now",
                          confirm=True)

    def test_branch_name_validation(self):
        with self.assertRaises(gitops.GitError):
            gitops.create_branch(self.dir, "../evil",
                                 confirm=True)
        with self.assertRaises(gitops.GitError):
            gitops.create_branch(self.dir, "ok-name")

    def test_remotes_flag_credentials(self):
        runner = self._fake([
            (0, "true\n", ""),
            (0, "origin\thttps://user:secret@h/r.git"
                " (push)\nup\thttps://h/r.git (fetch)\n",
             ""),
        ])
        result = gitops.remotes(self.dir, runner=runner)
        flags = {r["name"]: r["has_credentials"]
                 for r in result["remotes"]}
        self.assertTrue(flags["origin"])
        self.assertFalse(flags["up"])
        # secret must not leak into the rendered URL
        self.assertNotIn("secret",
                         result["remotes"][0]["url"])


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    @staticmethod
    def _manifest(**over):
        data = {"id": "org.example.ext",
                "name": "Example", "version": "1.0.0",
                "kind": "templates",
                "permissions": ["notifications"]}
        data.update(over)
        return data

    def test_validate_good_and_bad(self):
        self.assertTrue(extensions.validate_manifest(
            self._manifest())["valid"])
        bad = extensions.validate_manifest(
            self._manifest(id="Bad ID", kind="rootkit"))
        self.assertFalse(bad["valid"])
        self.assertGreaterEqual(len(bad["errors"]), 2)

    def test_executes_code_warns(self):
        check = extensions.validate_manifest(
            self._manifest(executes_code=True))
        self.assertTrue(any("does NOT run" in w
                            for w in check["warnings"]))

    def test_install_requires_confirmations(self):
        path = self.dir / "extension.json"
        path.write_text(json.dumps(self._manifest()))
        with self.assertRaises(
                extensions.ExtensionError):
            extensions.install_extension(path)
        with self.assertRaises(
                extensions.ExtensionError):
            extensions.install_extension(
                path, confirm=True)  # permissions review

    def test_install_list_toggle(self):
        path = self.dir / "extension.json"
        path.write_text(json.dumps(self._manifest()))
        result = extensions.install_extension(
            path, confirm=True, confirm_permissions=True)
        self.assertTrue(result["installed"])
        listed = extensions.list_extensions()
        self.assertEqual(listed["count"], 1)
        self.assertTrue(listed["extensions"][0]
                        ["enabled"])
        toggled = extensions.set_enabled(
            "org.example.ext", False)
        self.assertFalse(toggled["enabled"])
        listed2 = extensions.list_extensions()
        self.assertFalse(listed2["extensions"][0]
                         ["enabled"])


class AiAssistTests(unittest.TestCase):
    def test_explain_code(self):
        src = ('"""Doc."""\nimport os\n'
               "class App:\n    def run(self):\n"
               "        pass\n")
        result = aiassist.explain_code(src, "a.py")
        self.assertTrue(result["ok"])
        self.assertIn("App", result["classes"])
        self.assertIn("Doc.", result["summary"])

    def test_explain_code_syntax_error(self):
        result = aiassist.explain_code("x = (\n")
        self.assertFalse(result["ok"])

    def test_explain_build_error(self):
        result = aiassist.explain_build_error(
            "ModuleNotFoundError: No module named "
            "'requests'")
        self.assertTrue(result["matched"])
        self.assertIn("imported", result["matched"][0]
                      ["explanation"])

    def test_scaffold_tests_skips_explicitly(self):
        src = "def compute(x):\n    return x + 1\n"
        result = aiassist.scaffold_tests(src,
                                         "calc")
        self.assertIn("skipTest", result["source"])
        self.assertIn("test_compute",
                      result["source"])

    def test_suggest_component(self):
        result = aiassist.suggest_component(
            "button", cid="ok_btn", text="OK")
        self.assertEqual(result["component"]["id"],
                         "ok_btn")

    def test_llm_requires_consent(self):
        result = aiassist.explain_with_ai("anything")
        self.assertFalse(result["available"])
        self.assertIn("opt-in", result["detail"])


class EngineTemplateTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_template_discovery_merges_sources(self):
        listing = engine.list_templates()
        ids = {t["id"] for t in listing["templates"]}
        self.assertIn("visual-qt-app", ids)
        self.assertIn("visual-settings-app", ids)
        self.assertIn("visual-file-utility", ids)
        if SDK_OK:
            self.assertIn("basic-python-qt", ids)

    def test_create_visual_project_roundtrip(self):
        out = self.dir / "out"
        created = engine.create_project(
            "My Cool App", template_id="visual-qt-app",
            dest_parent=str(out))
        root = Path(created["created"])
        text = (root / "src/main.py").read_text()
        self.assertNotIn("{{", text)
        self.assertIn("My Cool App", text)
        design = designer.load_design(root)
        # design.json keeps its template window title;
        # the manifest carries the project name
        self.assertTrue(design["window"]["title"])
        # generated UI matches its checksum on arrival
        regenerated = designer.generate_to_project(
            root)
        self.assertTrue(regenerated["file"]
                        .startswith("ui_"))
        info = engine.open_project(root)
        self.assertTrue(info["is_dayo_project"])

    def test_create_visual_project_duplicate_refused(self):
        out = self.dir / "out"
        engine.create_project(
            "Dup App", template_id="visual-qt-app",
            dest_parent=str(out))
        with self.assertRaises(engine.StudioError):
            engine.create_project(
                "Dup App", template_id="visual-qt-app",
                dest_parent=str(out))

    @unittest.skipUnless(SDK_OK, "dayo_sdk absent")
    def test_create_sdk_project_delegates(self):
        out = self.dir / "sdkout"
        created = engine.create_project(
            "Sdk App", template_id="basic-python-qt",
            dest_parent=str(out))
        self.assertEqual(created["via"], "dayo-sdk")
        root = Path(created["created"])
        self.assertTrue((root / "dayo.json").is_file())

    def test_shipped_studio_templates_valid(self):
        root = engine._templates_root()
        for tid in engine.STUDIO_TEMPLATES:
            tdir = root / tid
            self.assertTrue(tdir.is_dir(), tid)
            manifest = json.loads(
                (tdir / "dayo.json").read_text())
            self.assertTrue(manifest["app_id"], tid)
            design = designer.load_design(tdir)
            self.assertTrue(design["components"], tid)
            for py in (tdir / "src").glob("*.py"):
                compile(py.read_text(), str(py),
                        "exec")

    def test_handle_intent(self):
        result = engine.handle_intent(
            "list templates please")
        self.assertEqual(result["intent"],
                         "list_templates")
        unknown = engine.handle_intent("do a thing")
        self.assertEqual(unknown["intent"], "unknown")
        self.assertFalse(unknown["executed"])


class ShippedFileTests(unittest.TestCase):
    def test_cli_and_gui_compile(self):
        for name in ("dayo-studio", "dayo-studio-center"):
            path = PKG / "usr/bin" / name
            self.assertTrue(path.is_file(), name)
            compile(path.read_text(), name, "exec")
            if name == "dayo-studio":
                self.assertTrue(os.access(
                    path, os.X_OK))

    def test_desktop_entry_consistent(self):
        desktop = (PKG / "usr/share/applications"
                   / "org.dayostudio.Center.desktop") \
            .read_text()
        self.assertIn("Exec=dayo-studio-center\n",
                      desktop)
        icon = PKG / "usr/share/icons/hicolor" \
            / "scalable/apps" \
            / "org.dayostudio.Center.svg"
        self.assertTrue(icon.is_file())
        self.assertIn("Icon=org.dayostudio.Center",
                      desktop)

    def test_debian_install_literal_files_exist(self):
        install = (PKG / "debian/install").read_text()
        for line in install.splitlines():
            line = line.strip()
            if not line:
                continue
            src = line.split()[0]
            self.assertNotIn("*", src)
            self.assertTrue((PKG / src).exists(), src)
        control = (PKG / "debian/control").read_text()
        self.assertIn("dayoos-sdk", control)
        self.assertIn("python3-pyqt6", control)

    def test_docs_present(self):
        docs = PKG / "usr/share/doc/dayoos-studio"
        for name in ("README.md", "GETTING-STARTED.md",
                     "PROJECTS.md", "DESIGNER.md",
                     "EDITOR.md", "BUILD-RUN.md",
                     "DEBUGGING.md", "PACKAGING.md",
                     "SDK.md", "SECURITY.md",
                     "GIT-AI.md"):
            self.assertTrue((docs / name).is_file(),
                            name)


if __name__ == "__main__":
    unittest.main()
