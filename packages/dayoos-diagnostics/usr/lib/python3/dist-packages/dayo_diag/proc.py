"""Structured process execution (house pattern).

List argv only, no shell, timeouts, capped output.
Used for systemctl/journalctl/systemd-analyze/lspci/
lsusb/vmstat calls. A test fake runner can be injected
as runner(argv, timeout) -> (rc, out, err).
"""

import shutil
import subprocess

MAX_OUTPUT = 400_000


class ProcError(Exception):
    pass


def which(tool):
    return shutil.which(tool)


def run(argv, timeout=60, runner=None):
    if runner is not None:
        return runner(list(argv), timeout)
    try:
        proc = subprocess.run(
            list(argv), capture_output=True, text=True,
            timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProcError(f"{argv[0]}: {exc}") from exc
    return proc.returncode, (proc.stdout or "")[:MAX_OUTPUT], \
        (proc.stderr or "")[:MAX_OUTPUT]
