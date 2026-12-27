"""Build, test, run supervision (Phase 28 §6/§9).

Build/test/clean delegate to Phase 20 `dayo_sdk.project`
when importable (validation first, build.command →
Makefile → compileall ladder, unittest discovery).
Fallback for SDK-less installs: compileall + unittest
discovery implemented identically. Running an app is a
supervised unprivileged subprocess (cwd=project,
scrubbed environment — sudo/polkit vars stripped)
with log capture and explicit stop; GUI apps without a
display say so instead of pretending to launch.
Build-system detection reports cmake/meson/cargo/gradle
when their project files exist, executed only when the
toolchain is present (capability-gated, argv shown).
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from . import audit, editor, sdkaccess, workspace

BUILD_MARKERS = {
    "CMakeLists.txt": "cmake",
    "meson.build": "meson",
    "Cargo.toml": "cargo",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "pubspec.yaml": "flutter",
    "Makefile": "make",
}


class BuildError(Exception):
    pass


def detect_build_system(project_dir):
    root = Path(project_dir)
    found = []
    for marker, tool in BUILD_MARKERS.items():
        if (root / marker).is_file():
            found.append({
                "marker": marker, "tool": tool,
                "tool_present": shutil.which(tool)
                is not None if tool != "make" else
                shutil.which("make") is not None,
            })
    has_src = (root / "src").is_dir()
    return {"markers": found,
            "python_src": has_src,
            "dayo_sdk_available": sdkaccess.available(),
            "detail": "build.command in dayo.json wins; "
                      "then SDK ladder (Makefile → "
                      "compileall)"}


def _fallback_build(project_dir):
    root = workspace.project_root(project_dir)
    check = editor.compile_check_tree(root)
    return {"built": check["ok"],
            "stage": "compile-check-fallback",
            "output": (f"{check['checked']} file(s) "
                       f"checked; "
                       f"{len(check['problems'])} "
                       f"problem(s)"),
            "problems": check["problems"],
            "via": "studio-fallback"}


def build(project_dir):
    try:
        result = sdkaccess.project_build(project_dir)
        result["via"] = "dayo-sdk"
        root = Path(project_dir)
    except sdkaccess.SdkUnavailable as exc:
        result = _fallback_build(project_dir)
        result["sdk_error"] = str(exc)
        root = Path(project_dir)
    audit.record("project.build", str(root),
                 built=bool(result.get("built")),
                 via=result.get("via"))
    return result


def test(project_dir):
    try:
        result = sdkaccess.project_test(project_dir)
        result["via"] = "dayo-sdk"
    except sdkaccess.SdkUnavailable as exc:
        root = workspace.project_root(project_dir)
        tests = root / "tests"
        if not tests.is_dir():
            return {"passed": False, "stage": "none",
                    "output": "no tests/ directory",
                    "via": "studio-fallback",
                    "sdk_error": str(exc)}
        proc = subprocess.run(
            [sys.executable, "-m", "unittest",
             "discover", "-s", str(tests),
             "-t", str(root), "-v"],
            capture_output=True, text=True, timeout=600,
            cwd=str(root))
        result = {"passed": proc.returncode == 0,
                  "stage": "unittest-fallback",
                  "returncode": proc.returncode,
                  "output": (proc.stdout + proc.stderr)[-6000:],
                  "via": "studio-fallback"}
    audit.record("project.test", str(project_dir),
                 passed=bool(result.get("passed")))
    return result


def clean(project_dir):
    try:
        result = sdkaccess.project_clean(project_dir)
        removed = result.get("removed") \
            if isinstance(result, dict) else result
        return {"cleaned": True, "removed": removed,
                "via": "dayo-sdk"}
    except sdkaccess.SdkUnavailable:
        root = workspace.project_root(project_dir)
        removed = []
        for name in ("build", "dist"):
            target = root / name
            if target.is_dir() and \
                    target.resolve().parent == root:
                shutil.rmtree(target)
                removed.append(name)
        for cache in root.rglob("__pycache__"):
            if cache.is_dir():
                shutil.rmtree(cache, ignore_errors=True)
                removed.append(
                    str(cache.relative_to(root)))
        return {"cleaned": True, "removed": removed,
                "via": "studio-fallback"}


def _scrubbed_env():
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("SUDO_", "PKEXEC")):
            del env[key]
    env.pop("DISPLAY", None) if False else None
    return env


class RunSession:
    """Supervised unprivileged app process."""

    def __init__(self, project_dir, argv):
        self.project_dir = str(project_dir)
        self.argv = list(argv)
        self.proc = None
        self.started_at = None

    def start(self):
        if self.proc is not None \
                and self.proc.poll() is None:
            raise BuildError("already running")
        self.proc = subprocess.Popen(
            self.argv, cwd=self.project_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,
            env=_scrubbed_env())
        self.started_at = time.time()
        audit.record("project.run",
                     self.project_dir,
                     argv=" ".join(self.argv[:3]))
        return {"launched": True, "pid": self.proc.pid,
                "argv": self.argv}

    def poll(self):
        if self.proc is None:
            return {"running": False,
                    "detail": "never started"}
        rc = self.proc.poll()
        return {"running": rc is None,
                "returncode": rc,
                "seconds": round(
                    time.time() - self.started_at, 1)
                if self.started_at else None}

    def stop(self, timeout=5):
        if self.proc is None or \
                self.proc.poll() is not None:
            return {"stopped": False,
                    "detail": "not running"}
        self.proc.send_signal(signal.SIGTERM)
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=timeout)
        audit.record("project.stop",
                     self.project_dir,
                     pid=self.proc.pid)
        return {"stopped": True,
                "returncode": self.proc.returncode}

    def output(self, limit=8000):
        if self.proc is None:
            return {"output": ""}
        if self.proc.poll() is None:
            self.stop(timeout=2)
        try:
            out, _ = self.proc.communicate(timeout=5)
        except Exception:  # noqa: BLE001
            out = ""
        return {"output": (out or "")[-limit:],
                "returncode": self.proc.returncode}


def run_project(project_dir, wait=False, timeout=30):
    """Delegate to SDK runner when available (bounded);
    supervised session for GUI/long-running entries."""
    root = workspace.project_root(project_dir)
    info = workspace.load_manifest(root)
    manifest = info.get("manifest") or {}
    entry_rel = manifest.get("entry_point", "")
    entry = root / entry_rel if entry_rel else None
    if not entry_rel or not entry.is_file():
        return {"launched": False,
                "detail": f"entry point missing: "
                          f"{entry_rel or '(unset)'}"}
    kind = manifest.get("kind", "gui")
    if kind == "gui" and not os.environ.get("DISPLAY") \
            and not os.environ.get("WAYLAND_DISPLAY"):
        return {"launched": False,
                "detail": "GUI project but no display "
                          "in this environment (headless "
                          "sandbox) — open Dayo Studio "
                          "in a desktop session to run "
                          "it; nothing was faked",
                "entry_point": entry_rel}
    argv = [sys.executable, str(entry)] \
        if entry.suffix == ".py" else [str(entry)]
    session = RunSession(root, argv)
    started = session.start()
    if wait:
        try:
            rc = session.proc.wait(timeout=timeout)
            out = session.output()
            return {"launched": True,
                    "returncode": rc,
                    "output": out["output"],
                    "detail": "exited cleanly"
                    if rc == 0 else
                    "process reported failure"}
        except subprocess.TimeoutExpired:
            session.stop()
            return {"launched": True,
                    "timed_out": True,
                    "output": session.output()[
                        "output"],
                    "detail": f"still running after "
                              f"{timeout}s — stopped"}
    return {**started, "session": "supervised",
            "detail": "use stop/output via the Studio "
                      "session handle"}


def run_console(project_dir, timeout=30):
    """Bounded run for console entries (tests/CI)."""
    return run_project(project_dir, wait=True,
                       timeout=timeout)
