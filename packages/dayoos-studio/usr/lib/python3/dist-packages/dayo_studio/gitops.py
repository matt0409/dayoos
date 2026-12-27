"""Safe git operations (Phase 28 §10).

Structured argv only. Capabilities: status (porcelain
parsed), init, add-all, commit (explicit message +
confirmation), branch list/create, log, diff, remotes.
There is deliberately **no force-push and no push at
all** in Studio v1; remote URLs containing credentials
(userinfo) are refused, and tokens are never read,
stored or echoed. Identity comes from the user's git
config; Studio never invents it.
"""

import re
from pathlib import Path

from . import audit, proc as _proc

_CRED_URL_RE = re.compile(r"://[^/@\s]+@")
_TOKEN_RE = re.compile(
    r"(ghp_|github_pat_|glpat-|AKIA|xox[baprs]-)"
    r"[A-Za-z0-9_]+")


class GitError(Exception):
    pass


def _scrub(text):
    text = _TOKEN_RE.sub("[redacted]", str(text or ""))
    # never echo credentials embedded in remote URLs
    return re.sub(r"://[^/@\s]+@", "://[redacted]@",
                  text)


def _run(project_dir, args, runner=None, timeout=120):
    tool = _proc.which("git")
    if not tool and runner is None:
        raise GitError(
            "git not found — install it via App Center")
    argv = [tool or "git", *args]
    try:
        rc, out, err = _proc.run(
            argv, timeout=timeout, runner=runner,
            cwd=str(project_dir))
    except _proc.ProcError as exc:
        raise GitError(str(exc)) from exc
    return rc, out, err


def is_repo(project_dir, runner=None):
    rc, _out, _err = _run(
        project_dir, ["rev-parse", "--is-inside-work-tree"],
        runner=runner)
    return rc == 0


def init_repo(project_dir, confirm=False, runner=None):
    if not confirm:
        raise GitError(
            "git init requires explicit confirmation")
    root = Path(project_dir)
    root.mkdir(parents=True, exist_ok=True)
    rc, out, err = _run(root, ["init"], runner=runner)
    if rc != 0:
        raise GitError(
            f"git init failed: {_scrub(err or out)}")
    audit.record("git.init", str(root))
    return {"initialized": True, "root": str(root),
            "detail": _scrub(out).strip()[:200]}


def status(project_dir, runner=None):
    if not is_repo(project_dir, runner=runner):
        return {"is_repo": False, "entries": [],
                "detail": "not a git repository "
                          "(use `dayo-studio git-init "
                          "--yes`)"}
    rc, out, err = _run(
        project_dir, ["status", "--porcelain"],
        runner=runner)
    entries = []
    for line in out.splitlines():
        if len(line) >= 4:
            entries.append({
                "status": line[:2].strip(),
                "path": line[3:].strip()})
    return {"is_repo": True, "entries": entries,
            "count": len(entries),
            "clean": not entries}


def add_all(project_dir, runner=None):
    rc, out, err = _run(project_dir,
                        ["add", "-A"], runner=runner)
    if rc != 0:
        raise GitError(
            f"git add failed: {_scrub(err or out)}")
    audit.record("git.add", str(project_dir))
    return {"staged": True}


def commit(project_dir, message, confirm=False,
           runner=None):
    text = str(message or "").strip()
    if not text:
        raise GitError("commit message required")
    if not confirm:
        raise GitError(
            "committing requires explicit confirmation")
    if _TOKEN_RE.search(text):
        raise GitError(
            "commit message looks like it contains a "
            "token — refusing; store secrets outside "
            "the repo")
    rc, out, err = _run(
        project_dir, ["commit", "-m", text],
        runner=runner)
    if rc != 0:
        raise GitError(
            f"git commit failed: {_scrub(err or out)} "
            f"(is user.name/user.email configured?)")
    audit.record("git.commit", str(project_dir),
                 message=text[:80])
    return {"committed": True,
            "output": _scrub(out).strip()[:300]}


def branches(project_dir, runner=None):
    if not is_repo(project_dir, runner=runner):
        return {"is_repo": False, "branches": []}
    rc, out, _err = _run(
        project_dir, ["branch", "--list"],
        runner=runner)
    rows = []
    for line in out.splitlines():
        current = line.startswith("*")
        name = line.lstrip(" *").strip()
        if name:
            rows.append({"name": name,
                         "current": current})
    return {"is_repo": True, "branches": rows}


def create_branch(project_dir, name, confirm=False,
                  runner=None):
    if not confirm:
        raise GitError(
            "creating a branch requires confirmation")
    branch = str(name or "").strip()
    if not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) \
            or ".." in branch:
        raise GitError(f"invalid branch name {name!r}")
    rc, out, err = _run(
        project_dir, ["checkout", "-b", branch],
        runner=runner)
    if rc != 0:
        raise GitError(
            f"branch create failed: "
            f"{_scrub(err or out)}")
    audit.record("git.branch", branch)
    return {"created": branch}


def log(project_dir, limit=20, runner=None):
    if not is_repo(project_dir, runner=runner):
        return {"is_repo": False, "commits": []}
    rc, out, _err = _run(
        project_dir,
        ["log", f"--max-count={int(limit)}",
         "--format=%H|%h|%an|%ad|%s",
         "--date=iso"], runner=runner)
    commits = []
    for line in out.splitlines():
        parts = line.split("|", 4)
        if len(parts) == 5:
            commits.append({
                "hash": parts[1], "full_hash": parts[0],
                "author": parts[2], "date": parts[3],
                "subject": parts[4]})
    return {"is_repo": True, "commits": commits}


def diff(project_dir, staged=False, runner=None):
    if not is_repo(project_dir, runner=runner):
        return {"is_repo": False, "diff": ""}
    args = ["diff"]
    if staged:
        args.append("--cached")
    rc, out, _err = _run(project_dir, args,
                         runner=runner)
    return {"is_repo": True,
            "staged": bool(staged),
            "diff": _scrub(out)[:20000]}


def remotes(project_dir, runner=None):
    if not is_repo(project_dir, runner=runner):
        return {"is_repo": False, "remotes": []}
    rc, out, _err = _run(
        project_dir, ["remote", "-v"], runner=runner)
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3:
            url = parts[1]
            rows.append({
                "name": parts[0],
                "url": _scrub(url),
                "has_credentials":
                bool(_CRED_URL_RE.search(url)),
                "direction": parts[2]})
    return {"is_repo": True, "remotes": rows,
            "note": "credential-bearing URLs are "
                    "flagged, never used by Studio; "
                    "push/pull stays in your terminal "
                    "with your own credentials"}
