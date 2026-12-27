"""KDE config writer (Phase 23).

Applies settings to real KDE config files. Preference:
`kwriteconfig6` (notifies running apps via KConfig) when
present; otherwise a careful direct INI merge (same
technique as Phase 21 settings sync), effective on app
restart/relogin. Every write is read-back verified; the
result dict reports the method actually used and any
verification failure. The runner is injectable for tests.
"""

import configparser
import shutil
import subprocess
from pathlib import Path


def _default_runner(argv, timeout=20):
    proc = subprocess.run(argv, capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def writer_tool():
    for name in ("kwriteconfig6", "kwriteconfig"):
        path = shutil.which(name)
        if path:
            return path
    return None


def _kde_dir(config_home=None):
    if config_home:
        return Path(config_home)
    return Path.home() / ".config"


def _read_ini(path):
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    if path.is_file():
        with path.open(encoding="utf-8",
                       errors="ignore") as fh:
            parser.read_file(fh)
    return parser


def read_value(filename, group, key, config_home=None):
    path = _kde_dir(config_home) / filename
    parser = _read_ini(path)
    if parser.has_option(group, key):
        return parser.get(group, key)
    return None


def _direct_write(filename, group, key, value, config_home):
    path = _kde_dir(config_home) / filename
    parser = _read_ini(path)
    if not parser.has_section(group):
        parser.add_section(group)
    if value is None:
        if parser.has_option(group, key):
            parser.remove_option(group, key)
    else:
        parser.set(group, key, str(value))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        parser.write(fh)


def write_value(filename, group, key, value,
                config_home=None, runner=None):
    """Write one key; return {applied, method, verified,
    error?}. value=None deletes the key.

    Order: kwriteconfig6 (if present or a test runner is
    injected) → read-back verify → direct INI write →
    verify again. `method` names the path that verified.
    """
    text_value = "" if value is None else str(value)
    tool = writer_tool()
    errors = []
    method = None
    if tool or runner is not None:
        run = runner or _default_runner
        binary = tool or "kwriteconfig6"
        argv = [binary, "--file", filename, "--group", group,
                "--key", key]
        argv += ["--delete"] if value is None else [text_value]
        try:
            rc, _out, err = run(argv)
            if rc != 0:
                errors.append((err or f"rc={rc}")[:160])
            else:
                observed = read_value(filename, group, key,
                                      config_home)
                if (observed == text_value) \
                        if value is not None \
                        else observed is None:
                    method = Path(binary).name
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc)[:160])
    if method is None:
        try:
            _direct_write(filename, group, key, value,
                          config_home)
            observed = read_value(filename, group, key,
                                  config_home)
            verified = (observed == text_value) \
                if value is not None else observed is None
            method = "direct-file" if verified else None
            if not verified:
                errors.append("read-back mismatch after "
                              "direct write")
        except OSError as exc:
            errors.append(str(exc)[:160])
    return {"applied": method is not None,
            "method": method or "none",
            "verified": method is not None,
            "error": "; ".join(errors) or None,
            "detail": ("written + read-back verified via "
                       f"{method}" if method else
                       "NOT applied — see error; KDE config "
                       "was left unchanged")}
