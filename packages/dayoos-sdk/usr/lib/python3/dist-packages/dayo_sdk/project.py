"""Dayo project build/test/run/clean (Phase 20).

All operations run real subprocesses in the project
directory and propagate their exit codes. A failed build
is reported as failed — "successful build" is never
claimed when the compiler/command failed.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from . import manifest as _manifest


class ProjectError(Exception):
    pass


def _run(argv, cwd, timeout=1200):
    try:
        proc = subprocess.run(
            argv, cwd=str(cwd), capture_output=True,
            text=True, timeout=timeout)
        return proc.returncode, proc.stdout or "", \
            proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def load(project_dir):
    return _manifest.load_dayofile(project_dir)


def _abs(project_dir):
    return Path(project_dir).expanduser().resolve()


def build(project_dir, runner=None):
    """Run the project's build.

    Order: explicit `build.command` from dayo.json, else a
    Makefile `all` target, else (Python projects) compileall
    over src/. CMake projects need cmake (doctor checks).
    """
    project = _abs(project_dir)
    data = load(project)
    run = runner or _run
    check = _manifest.validate_project(project)
    if not check["valid"]:
        return {"built": False,
                "stage": "validation",
                "errors": check["errors"],
                "output": "fix manifest errors first"}
    build_cfg = data.get("build") or {}
    command = build_cfg.get("command")
    if command:
        rc, out, err = run(list(command), project)
        return {"built": rc == 0, "stage": "build.command",
                "returncode": rc,
                "output": (out + err)[-4000:]}
    makefile = project / "Makefile"
    if makefile.is_file():
        if not shutil.which("make"):
            return {"built": False, "stage": "make",
                    "output": "make not found (dayo doctor)"}
        rc, out, err = run(["make", "-C", str(project)],
                           project)
        return {"built": rc == 0, "stage": "make",
                "returncode": rc,
                "output": (out + err)[-4000:]}
    src = project / "src"
    if src.is_dir():
        rc, out, err = run(
            [sys.executable, "-m", "compileall", "-q",
             str(src)], project)
        return {"built": rc == 0,
                "stage": "compileall",
                "returncode": rc,
                "output": (out + err)[-4000:],
                "detail": "syntax-checked src/ with "
                          "compileall (no build.command "
                          "or Makefile declared)"}
    return {"built": False, "stage": "none",
            "output": "no build.command, Makefile or src/ "
                      "found — declare build.command in "
                      "dayo.json"}


def test(project_dir, runner=None):
    """Run the project's test suite.

    Discovery: `tests/` via unittest by default; a
    `test.command` in dayo.json overrides. Exit code is
    propagated — failures are failures."""
    project = _abs(project_dir)
    data = load(project)
    run = runner or _run
    test_cfg = data.get("test") or {}
    command = test_cfg.get("command")
    if command:
        rc, out, err = run(list(command), project)
        return {"passed": rc == 0, "stage": "test.command",
                "returncode": rc,
                "output": (out + err)[-6000:]}
    tests = project / "tests"
    if tests.is_dir():
        rc, out, err = run(
            [sys.executable, "-m", "unittest", "discover",
             "-s", str(tests), "-t", str(project), "-v"],
            project)
        return {"passed": rc == 0, "stage": "unittest",
                "returncode": rc,
                "output": (out + err)[-6000:]}
    return {"passed": False, "stage": "none",
            "output": "no tests/ directory and no "
                      "test.command declared"}


def run_project(project_dir, runner=None):
    """Launch the declared entry point. GUI entries need a
    display + PyQt6; the result says so instead of faking
    a launch."""
    project = _abs(project_dir)
    data = load(project)
    entry = project / data.get("entry_point", "")
    if not entry.is_file():
        return {"launched": False,
                "detail": f"entry point missing: "
                          f"{data.get('entry_point')}"}
    if entry.suffix == ".py":
        argv = [sys.executable, str(entry)]
    else:
        argv = [str(entry)]
    run = runner or _run
    rc, out, err = run(argv, project)
    return {"launched": rc == 0, "returncode": rc,
            "argv": argv,
            "detail": ("exited cleanly" if rc == 0 else
                       "process reported failure (see "
                       "output; GUI apps also need a "
                       "display_session)"),
            "output": (out + err)[-3000:]}


def clean(project_dir):
    """Remove build artifacts inside the project only."""
    project = Path(project_dir).resolve()
    removed = []
    for name in ("build", "dist"):
        target = project / name
        if target.is_dir():
            # Safety: never delete through a symlink escape.
            if target.resolve().parent != project:
                continue
            shutil.rmtree(target)
            removed.append(name)
    for cache in project.rglob("__pycache__"):
        if cache.is_dir():
            shutil.rmtree(cache, ignore_errors=True)
            removed.append(str(cache.relative_to(project)))
    for pyc in project.rglob("*.pyc"):
        pyc.unlink(missing_ok=True)
    return {"cleaned": True, "removed": removed,
            "detail": "removed build/, dist/, __pycache__ "
                      "inside the project only"}
