"""Permission management (§15) via native APIs.

Inspection: stat + pwd/grp names + rwx triplets; ACLs
via getfacl when present. Modification: chmod (octal or
simple symbolic) with confirmation; recursive changes
need a second explicit flag; critical system paths are
refused outright. chown is plan-only (needs root via
the privileged helper) — Dayo never offers silent
privilege escalation.
"""

import grp
import os
import pwd
import re
from pathlib import Path

from . import audit, proc as _proc

CRITICAL_PREFIXES = ("/etc", "/boot", "/usr", "/bin",
                     "/sbin", "/lib", "/lib64", "/sys",
                     "/proc", "/dev", "/run")
SYMBOLIC_RE = re.compile(
    r"^[ugoa][+-][rwx]+(,[ugoa][+-][rwx]+)*$")


class PermError(Exception):
    pass


def _is_critical(path):
    text = "/" + str(Path(path)).strip("/")
    return any(text == prefix
               or text.startswith(prefix + "/")
               for prefix in CRITICAL_PREFIXES) \
        or text in ("/", "")


def _triplet(mode_bits, shift):
    bits = (mode_bits >> shift) & 0o7
    return (("r" if bits & 4 else "-")
            + ("w" if bits & 2 else "-")
            + ("x" if bits & 1 else "-"))


def inspect(path):
    p = Path(path)
    try:
        st = p.stat()
    except OSError as exc:
        raise PermError(f"cannot stat {path}: {exc}") \
            from exc
    try:
        owner = pwd.getpwuid(st.st_uid).pw_name
    except (KeyError, OverflowError):
        owner = str(st.st_uid)
    try:
        group = grp.getgrgid(st.st_gid).gr_name
    except (KeyError, OverflowError):
        group = str(st.st_gid)
    mode = st.st_mode & 0o7777
    return {
        "path": str(p), "owner": owner,
        "owner_uid": st.st_uid, "group": group,
        "group_gid": st.st_gid,
        "mode_octal": oct(mode),
        "owner_rwx": _triplet(mode, 6),
        "group_rwx": _triplet(mode, 3),
        "other_rwx": _triplet(mode, 0),
        "setuid": bool(mode & 0o4000),
        "setgid": bool(mode & 0o2000),
        "sticky": bool(mode & 0o1000),
        "is_dir": p.is_dir(),
    }


def acl(path, runner=None):
    tool = _proc.which("getfacl")
    if not tool and runner is None:
        return {"available": False,
                "detail": "getfacl (acl package) not "
                          "present; basic mode bits "
                          "shown by inspect()"}
    rc, out, err = _proc.run([tool or "getfacl", str(path)],
                             timeout=20, runner=runner)
    return {"available": rc == 0,
            "entries": [ln.strip() for ln in
                        out.splitlines()
                        if ":" in ln][:50],
            "detail": None if rc == 0 else
            (err or out).strip()[:200]}


def _parse_mode(spec, current):
    text = str(spec or "").strip()
    if re.fullmatch(r"[0-7]{3,4}", text):
        return int(text, 8)
    if SYMBOLIC_RE.match(text):
        mode = current
        for clause in text.split(","):
            who, op, perms = re.match(
                r"([ugoa])([+-])([rwx]+)", clause) \
                .groups()
            targets = {"u": 6, "g": 3, "o": 0}
            shifts = [targets[who]] if who != "a" \
                else [6, 3, 0]
            bits = 0
            if "r" in perms:
                bits |= 4
            if "w" in perms:
                bits |= 2
            if "x" in perms:
                bits |= 1
            for shift in shifts:
                if op == "+":
                    mode |= bits << shift
                else:
                    mode &= ~(bits << shift)
        return mode & 0o7777
    raise PermError(
        f"invalid mode {spec!r} (octal like 755 or "
        f"symbolic like u+x, g-w)")


def chmod(path, mode_spec, recursive=False,
          confirm=False, confirm_recursive=False):
    p = Path(path)
    if _is_critical(p):
        raise PermError(
            f"refusing permission changes on critical "
            f"system path {p} (use administrator tools)")
    if recursive and not confirm_recursive:
        raise PermError(
            "recursive permission changes need explicit "
            "second confirmation (confirm_recursive)")
    if not confirm:
        raise PermError(
            "changing permissions requires explicit "
            "confirmation")
    if not p.exists():
        raise PermError(f"missing: {path}")
    current = p.stat().st_mode & 0o7777
    new_mode = _parse_mode(mode_spec, current)
    targets = [p]
    if recursive and p.is_dir():
        targets = [p] + [q for q in p.rglob("*")
                         if not q.is_symlink()]
    changed = 0
    for target in targets:
        # directories keep x semantics via same mode;
        # files get same bits (caller chose absolute)
        os.chmod(target, new_mode)
        changed += 1
    audit.record("perm.chmod", str(p),
                 mode=oct(new_mode), recursive=recursive,
                 entries=changed)
    return {"changed": str(p), "mode": oct(new_mode),
            "entries": changed, "recursive": recursive,
            "warning": "recursive changes applied the "
                       "same mode to every entry; "
                       "re-inspect before relying on "
                       "mixed content" if recursive
            else None}


def chown_plan(path, owner, group=None):
    if _is_critical(path):
        raise PermError(
            f"refusing chown plan for critical path "
            f"{path}")
    owner_text = str(owner or "")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", owner_text):
        raise PermError(f"invalid owner {owner!r}")
    spec = owner_text + (f":{group}" if group else "")
    return {"planned": True, "executed": False,
            "argv": ["chown", spec, str(path)],
            "detail": "ownership changes need root: "
                      "run via pkexec/administrator "
                      "terminal; Dayo does not elevate "
                      "silently"}
