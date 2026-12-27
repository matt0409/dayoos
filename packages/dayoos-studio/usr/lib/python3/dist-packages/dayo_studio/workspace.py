"""Project workspace services (Phase 28 §2/§5).

Confined file access inside a project root (dayo.json
projects), file tree with standard exclusions, and
project-wide text search. Paths escaping the root are
refused — the editor surface can never become a general
file browser by accident.
"""

import json
from pathlib import Path

EXCLUDED_DIRS = frozenset({
    ".git", "__pycache__", "node_modules", ".venv",
    "build", "dist", ".tox", ".mypy_cache",
})
MAX_TREE_ENTRIES = 2000
MAX_SEARCH_BYTES = 200_000


class WorkspaceError(Exception):
    pass


def project_root(project_dir):
    root = Path(project_dir).expanduser().resolve()
    if not root.is_dir():
        raise WorkspaceError(
            f"project directory missing: {project_dir}")
    return root


def load_manifest(project_dir):
    root = project_root(project_dir)
    manifest = root / "dayo.json"
    if not manifest.is_file():
        return {"root": str(root), "manifest": None,
                "is_dayo_project": False,
                "detail": "no dayo.json — not a Dayo "
                          "SDK project (Studio can still "
                          "browse it)"}
    try:
        data = json.loads(manifest.read_text())
    except (OSError, ValueError) as exc:
        raise WorkspaceError(
            f"dayo.json unreadable: {exc}") from exc
    return {"root": str(root), "manifest": data,
            "is_dayo_project": True}


def _confined(root, rel_path):
    target = (root / rel_path).resolve()
    if target != root and root not in target.parents:
        raise WorkspaceError(
            f"path escapes project root: {rel_path}")
    return target


def file_tree(project_dir, max_entries=MAX_TREE_ENTRIES):
    root = project_root(project_dir)
    entries = []
    truncated = False
    for dirpath, dirnames, filenames in _walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in EXCLUDED_DIRS
            and not d.startswith(".git"))
        for name in sorted(dirnames):
            entries.append({
                "path": str(Path(dirpath, name)
                            .relative_to(root)),
                "kind": "directory"})
        for name in sorted(filenames):
            entries.append({
                "path": str(Path(dirpath, name)
                            .relative_to(root)),
                "kind": "file"})
        if len(entries) > max_entries:
            truncated = True
            entries = entries[:max_entries]
            break
    return {"root": str(root), "entries": entries,
            "count": len(entries),
            "truncated": truncated,
            "excluded_dirs": sorted(EXCLUDED_DIRS)}


def _walk(root):
    import os
    yield from os.walk(root)


def read_file(project_dir, rel_path):
    root = project_root(project_dir)
    target = _confined(root, rel_path)
    if not target.is_file():
        raise WorkspaceError(f"missing file: {rel_path}")
    try:
        text = target.read_text(errors="replace")
    except OSError as exc:
        raise WorkspaceError(
            f"cannot read {rel_path}: {exc}") from exc
    return {"path": str(target.relative_to(root)),
            "content": text,
            "size_bytes": len(text.encode()), "lines":
            text.count("\n") + (1 if text else 0)}


def write_file(project_dir, rel_path, content,
               overwrite=True):
    root = project_root(project_dir)
    target = _confined(root, rel_path)
    if target.exists() and not overwrite:
        raise WorkspaceError(
            f"refusing overwrite: {rel_path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(content))
    return {"written": str(target.relative_to(root)),
            "bytes": len(str(content).encode())}


def search_project(project_dir, query, extensions=None,
                   max_results=200):
    """Plain-text search over project files (bounded)."""
    root = project_root(project_dir)
    needle = str(query or "")
    if not needle:
        raise WorkspaceError("empty search query")
    exts = None
    if extensions:
        exts = {e.lstrip(".").lower()
                for e in extensions}
    matches = []
    scanned = 0
    for dirpath, dirnames, filenames in _walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in EXCLUDED_DIRS]
        for name in filenames:
            if exts is not None and Path(name).suffix \
                    .lstrip(".").lower() not in exts:
                continue
            full = Path(dirpath, name)
            try:
                if full.stat().st_size > MAX_SEARCH_BYTES:
                    continue
                text = full.read_text(errors="replace")
            except OSError:
                continue
            scanned += 1
            for idx, line in enumerate(
                    text.splitlines(), start=1):
                if needle in line:
                    matches.append({
                        "path": str(full.relative_to(root)),
                        "line": idx,
                        "text": line.strip()[:200]})
                    if len(matches) >= max_results:
                        return {"matches": matches,
                                "scanned_files": scanned,
                                "truncated": True}
    return {"matches": matches,
            "scanned_files": scanned,
            "truncated": False}


def python_files(project_dir):
    tree = file_tree(project_dir)
    return [e["path"] for e in tree["entries"]
            if e["kind"] == "file"
            and e["path"].endswith(".py")]
