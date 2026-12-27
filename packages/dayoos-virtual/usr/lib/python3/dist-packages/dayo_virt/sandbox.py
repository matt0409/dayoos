"""Sandbox environment (Phase 29 §8/§9).

Bubblewrap-first isolation: the user's home is unbound
by default, networks are unshared unless the profile
allows them, /tmp is disposable tmpfs, and the
environment is scrubbed of session secrets. Argv is
built in Python and shown before launch. Sessions are
supervised unprivileged subprocesses (like Phase 28
run sessions); disposable profiles destroy their
scratch state when the session ends.

A sandbox reduces risk; it does not guarantee complete
protection against every attack — stated in every UI
surface and doc.
"""

import os
import signal
import subprocess
import time
from pathlib import Path

from . import audit, proc as _proc

SCRUB_ENV = (
    "SSH_AUTH_SOCK", "SSH_AGENT_PID", "GPG_AGENT_INFO",
    "GNUPG_SOCKET", "DBUS_SESSION_BUS_ADDRESS",
    "SESSION_MANAGER", "XAUTHORITY",
    "KDE_SESSION_UID", "KDE_FULL_SESSION",
)


class SandboxError(Exception):
    pass


PROFILES = {
    "readonly-app": {
        "description": "Run an app with read-only "
                       "system and a writable tmpfs "
                       "/tmp; no network; home hidden.",
        "network": False, "home": "hidden",
        "tmp": "tmpfs", "writable": [], "die": True,
    },
    "dev-project": {
        "description": "Project directory bound "
                       "read-write; network allowed "
                       "for package downloads; home "
                       "otherwise hidden.",
        "network": True, "home": "project",
        "tmp": "tmpfs", "writable": [], "die": True,
    },
    "disposable": {
        "description": "Full throwaway home on tmpfs; "
                       "nothing persists after exit; "
                       "no network unless requested.",
        "network": False, "home": "tmpfs",
        "tmp": "tmpfs", "writable": [], "die": True,
    },
    "net-app": {
        "description": "Like readonly-app but with "
                       "network access (still no home, "
                       "still read-only system).",
        "network": True, "home": "hidden",
        "tmp": "tmpfs", "writable": [], "die": True,
    },
    "wine-test": {
        "description": "Disposable Wine prefix area in "
                       "a scratch dir bound rw; use "
                       "only for known installers. "
                       "Requires wine installed.",
        "network": False, "home": "tmpfs",
        "tmp": "tmpfs", "writable": [], "die": True,
        "needs_wine": True,
    },
}


def scrubbed_env(extra=None):
    env = dict(os.environ)
    for key in SCRUB_ENV:
        env.pop(key, None)
    for key in list(env):
        if key.startswith(("SUDO_", "PKEXEC")):
            del env[key]
    if extra:
        env.update({k: str(v) for k, v in extra.items()})
    return env


def build_bwrap_argv(command, profile="readonly-app",
                     project_dir=None, scratch_dir=None,
                     extra_binds=None, env_extra=None):
    """Pure argv builder for a Bubblewrap session."""
    if profile not in PROFILES:
        raise SandboxError(
            f"unknown profile {profile!r} (choose: "
            f"{', '.join(sorted(PROFILES))})")
    cfg = PROFILES[profile]
    command = [str(c) for c in (command or [])]
    if not command:
        raise SandboxError("sandbox command required")
    argv = [_proc.which("bwrap") or "bwrap"]
    argv += ["--ro-bind", "/usr", "/usr",
             "--ro-bind", "/etc", "/etc",
             "--proc", "/proc", "--dev", "/dev",
             "--tmpfs", "/tmp"]
    if cfg["tmp"] == "tmpfs":
        pass  # already tmpfs above
    home = str(Path.home())
    if cfg["home"] == "tmpfs":
        argv += ["--tmpfs", home]
    elif cfg["home"] == "project":
        if not project_dir:
            raise SandboxError(
                "dev-project profile needs "
                "project_dir")
        argv += ["--bind", str(project_dir),
                 str(project_dir)]
        argv += ["--setenv", "HOME",
                 str(Path(project_dir))]
    # readonly-app/net-app: home simply not bound
    if cfg.get("network") is False:
        argv.append("--unshare-net")
    argv.append("--unshare-pid")
    argv.append("--unshare-ipc")
    argv.append("--unshare-uts")
    argv.append("--die-with-parent")
    argv.append("--clearenv")
    env = scrubbed_env(env_extra)
    for key in ("PATH", "LANG", "LC_ALL", "TERM",
                "DISPLAY", "WAYLAND_DISPLAY",
                "XDG_RUNTIME_DIR"):
        if key in env:
            argv += ["--setenv", key, env[key]]
    for key, value in (env_extra or {}).items():
        argv += ["--setenv", str(key), str(value)]
    for bind in extra_binds or []:
        host = str(Path(bind["host"]).expanduser()
                   .resolve())
        home_resolved = str(Path.home().resolve())
        if not (host == home_resolved
                or host.startswith(home_resolved + "/")):
            raise SandboxError(
                f"sandbox bind {bind['host']!r} is "
                f"outside your home — refused")
        mode = "--ro-bind" if bind.get("readonly") \
            else "--bind"
        argv += [mode, host, str(bind["container"])]
    if scratch_dir:
        argv += ["--bind", str(scratch_dir),
                 "/sandbox-scratch"]
    argv += ["--", *command]
    return argv


def build_firejail_argv(command, profile="readonly-app"):
    """Firejail alternative when bubblewrap is absent."""
    cfg = PROFILES[profile]
    argv = [_proc.which("firejail") or "firejail",
            "--quiet", "--noprofile"]
    if cfg["home"] == "hidden":
        argv.append("--private=/tmp")
    if cfg.get("network") is False:
        argv.append("--net=none")
    argv += ["--", *[str(c) for c in command]]
    return argv


def available_engine():
    if _proc.which("bwrap"):
        return "bwrap"
    if _proc.which("firejail"):
        return "firejail"
    return None


class SandboxSession:
    """Supervised sandbox subprocess."""

    def __init__(self, argv, scratch_dir=None,
                 profile="readonly-app"):
        self.argv = list(argv)
        self.profile = profile
        self.scratch_dir = scratch_dir
        self.proc = None
        self.started_at = None

    def start(self):
        self.proc = subprocess.Popen(
            self.argv, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,
            env=scrubbed_env())
        self.started_at = time.time()
        audit.record("sandbox.start", self.profile,
                     pid=self.proc.pid)
        return {"launched": True, "pid": self.proc.pid,
                "argv": self.argv}

    def poll(self):
        if self.proc is None:
            return {"running": False,
                    "detail": "never started"}
        rc = self.proc.poll()
        return {"running": rc is None, "returncode": rc,
                "seconds": round(
                    time.time() - self.started_at, 1)
                if self.started_at else None}

    def stop(self, timeout=5):
        if self.proc is None \
                or self.proc.poll() is not None:
            return {"stopped": False,
                    "detail": "not running"}
        self.proc.send_signal(signal.SIGTERM)
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=timeout)
        audit.record("sandbox.stop", self.profile,
                     pid=self.proc.pid)
        self._cleanup_scratch()
        return {"stopped": True,
                "returncode": self.proc.returncode}

    def _cleanup_scratch(self):
        if self.scratch_dir and self.profile \
                in ("disposable", "wine-test"):
            import shutil
            shutil.rmtree(self.scratch_dir,
                          ignore_errors=True)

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


def launch(command, profile="readonly-app",
           project_dir=None, extra_binds=None,
           env_extra=None):
    """Supervised launch; returns (session, preview)."""
    cfg = PROFILES.get(profile)
    if cfg is None:
        raise SandboxError(
            f"unknown profile {profile!r}")
    if cfg.get("needs_wine") \
            and not _proc.which("wine"):
        raise SandboxError(
            "wine-test profile needs wine installed "
            "(App Center) — nothing was launched")
    engine = available_engine()
    if engine is None:
        raise SandboxError(
            "no sandbox engine installed (App "
            "Center: bubblewrap) — nothing launched; "
            "Dayo does not simulate isolation")
    scratch = None
    if profile == "disposable":
        import tempfile
        scratch = tempfile.mkdtemp(
            prefix="dayo-sandbox-")
    if engine == "bwrap":
        argv = build_bwrap_argv(
            command, profile=profile,
            project_dir=project_dir,
            scratch_dir=scratch,
            extra_binds=extra_binds,
            env_extra=env_extra)
    else:
        argv = build_firejail_argv(command, profile)
    session = SandboxSession(argv, scratch, profile)
    started = session.start()
    return {"session": session, **started,
            "profile": profile, "engine": engine,
            "warning": "sandbox reduces risk but does "
                       "not guarantee complete "
                       "protection"}


def run_bounded(command, profile="readonly-app",
                project_dir=None, timeout=60,
                extra_binds=None, env_extra=None):
    result = launch(command, profile=profile,
                    project_dir=project_dir,
                    extra_binds=extra_binds,
                    env_extra=env_extra)
    session = result["session"]
    try:
        rc = session.proc.wait(timeout=timeout)
        out = session.output()
        session._cleanup_scratch()
        return {"launched": True, "returncode": rc,
                "output": out["output"],
                "profile": profile,
                "argv": result["argv"]}
    except subprocess.TimeoutExpired:
        session.stop(timeout=2)
        return {"launched": True, "timed_out": True,
                "output": session.output()["output"],
                "profile": profile,
                "detail": f"stopped after {timeout}s"}
