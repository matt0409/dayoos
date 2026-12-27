"""Structured process execution (§11/§18).

Every external command in Phase 25 goes through here:
list argv, no shell, timeouts always set, output capped.
User input is validated by callers before it can reach
an argv slot; nothing is ever concatenated into a shell
string.
"""

import shutil
import subprocess

MAX_OUTPUT = 200_000


class ProcError(Exception):
    pass


def which(tool):
    return shutil.which(tool)


def run(argv, timeout=30, runner=None):
    """runner(argv, timeout) -> (rc, stdout, stderr) hook
    for tests; default is a capped subprocess call."""
    if runner is not None:
        return runner(list(argv), timeout)
    try:
        proc = subprocess.run(
            list(argv), capture_output=True, text=True,
            timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProcError(f"{argv[0]}: {exc}") from exc
    out = (proc.stdout or "")[:MAX_OUTPUT]
    err = (proc.stderr or "")[:MAX_OUTPUT]
    return proc.returncode, out, err


def run_checked(argv, timeout=30, runner=None):
    rc, out, err = run(argv, timeout=timeout, runner=runner)
    if rc != 0:
        raise ProcError(
            f"{' '.join(argv[:3])} failed (rc={rc}): "
            f"{(err or out).strip()[:300]}")
    return out
