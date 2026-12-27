"""Dayo Notification API (Phase 20).

Sends real desktop notifications via `notify-send` when the
desktop provides it. When it does not (headless/CI), the
call returns sent=False with the reason — notifications are
never faked. Action callbacks need D-Bus (org.freedesktop.
Notifications.ActionInvoked); the SDK documents that as a
future binding and does not pretend otherwise.
"""

import shutil
import subprocess


def notify_send_available():
    return shutil.which("notify-send") is not None


def send(title, body="", *, app_name="Dayo App",
         urgency="normal", icon=None, runner=None):
    """Display one notification.

    urgency: low/normal/critical (passed to notify-send).
    Returns {sent, reason/returncode, ...} — never raises
    for a missing desktop tool.
    """
    if urgency not in ("low", "normal", "critical"):
        raise ValueError(f"unknown urgency {urgency!r}")
    if not notify_send_available() and runner is None:
        return {"sent": False,
                "reason": "notify-send not available on this "
                          "system (no desktop notification "
                          "daemon/tool)",
                "title": title}
    argv = ["notify-send", f"--app-name={app_name}",
            f"--urgency={urgency}"]
    if icon:
        argv.append(f"--icon={icon}")
    argv += [title, body]
    if runner is not None:
        rc, out, err = runner(argv)
    else:
        try:
            proc = subprocess.run(argv, capture_output=True,
                                  text=True, timeout=15)
            rc, out, err = proc.returncode, proc.stdout, \
                proc.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            return {"sent": False, "reason": str(exc),
                    "title": title}
    return {"sent": rc == 0, "returncode": rc,
            "title": title,
            "output": (out + err)[:200]}
