"""Structured process execution (house pattern).

List argv only, no shell, timeouts, capped output.
Used for lsblk/udisksctl/smartctl/mkfs/fsck/tar/7z calls.
"""

import shutil
import subprocess

MAX_OUTPUT = 200_000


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
