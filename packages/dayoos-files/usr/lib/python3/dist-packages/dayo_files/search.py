"""File search & indexing (§3).

Two modes:
- Live walk search (default): filtered os.walk over
  chosen roots. Respects permissions (unreadable dirs
  counted as skipped, never fatal), skips sensitive
  locations by default.
- Opt-in SQLite index: user enables indexing for
  approved roots; the index lives in per-user data and
  stores only metadata (name/path/size/mtime/ext) —
  never file contents. Rebuild is explicit. No daemon,
  no boot autostart, no Baloo/Tracker duplication.

Content search (live mode only) reads text-like files
up to a size cap and skips binaries.
"""

import os
import sqlite3
import time
from pathlib import Path

from . import audit, config as _cfg, ops

TEXT_EXTENSIONS = {
    "txt", "md", "rst", "py", "js", "ts", "json", "toml",
    "yaml", "yml", "xml", "html", "css", "c", "h", "cpp",
    "java", "go", "rs", "sh", "log", "ini", "cfg", "csv",
    "tex", "org",
}
CONTENT_MAX_BYTES = 2_000_000
RESULT_CAP = 2000


class SearchError(Exception):
    pass


def default_excluded(root, exclusions):
    """True when any path segment chain matches an
    exclusion entry (relative name like '.ssh')."""
    parts = set(Path(root).parts)
    names = {Path(root).name}
    for entry in exclusions or []:
        entry_parts = Path(entry).parts
        if entry in parts or entry in names:
            return True
        if len(entry_parts) > 1 and \
                str(root).endswith(entry):
            return True
    return False


def _match_filters(info, query=None, extension=None,
                   min_size=None, max_size=None,
                   modified_after=None, modified_before=None,
                   kinds=("file", "dir")):
    name = info["name"].lower()
    if query and query.lower() not in name:
        return False
    kind = "dir" if info["is_dir"] else "file"
    if kind not in kinds:
        return False
    if extension:
        exts = {e.lower().lstrip(".") for e in
                (extension if isinstance(extension,
                                         (list, tuple))
                 else [extension])}
        if info["extension"] not in exts:
            return False
    if min_size is not None and \
            (info["size"] is None or info["size"] < min_size):
        return False
    if max_size is not None and \
            (info["size"] is None or info["size"] > max_size):
        return False
    if modified_after is not None and \
            info["mtime"] < modified_after:
        return False
    if modified_before is not None and \
            info["mtime"] > modified_before:
        return False
    return True


def _content_match(path, needle):
    p = Path(path)
    try:
        if p.stat().st_size > CONTENT_MAX_BYTES:
            return None  # too large: reported as skipped
        if p.suffix.lower().lstrip(".") \
                not in TEXT_EXTENSIONS:
            return None
        text = p.read_text(errors="ignore")
    except OSError:
        return False
    return needle.lower() in text.lower()


def walk_search(roots, query=None, extension=None,
                min_size=None, max_size=None,
                modified_after=None, modified_before=None,
                content=None, kinds=("file", "dir"),
                exclusions=None, limit=RESULT_CAP,
                state=None):
    """Live search. Returns matches + skipped counters."""
    state = state or _cfg.load_state()
    exclusions = exclusions or state.get(
        "index_exclusions") or list(_cfg.DEFAULT_EXCLUSIONS)
    results, skipped_dirs, content_skipped = [], 0, 0
    for root in roots or []:
        root_path = Path(root)
        if not root_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(
                root_path):
            # prune excluded + hidden vendor dirs
            kept = []
            for d in dirnames:
                full = Path(dirpath, d)
                if default_excluded(full, exclusions):
                    skipped_dirs += 1
                    continue
                kept.append(d)
            dirnames[:] = kept
            candidates = []
            for d in kept:
                candidates.append(Path(dirpath, d))
            for f in filenames:
                candidates.append(Path(dirpath, f))
            for candidate in candidates:
                try:
                    info = ops.file_info(candidate)
                except ops.OpsError:
                    skipped_dirs += 1
                    continue
                if not _match_filters(
                        info, query, extension, min_size,
                        max_size, modified_after,
                        modified_before, kinds):
                    continue
                if content and info["is_file"]:
                    hit = _content_match(candidate, content)
                    if hit is None:
                        content_skipped += 1
                        continue
                    if not hit:
                        continue
                    info = {**info, "content_match": True}
                results.append(info)
                if len(results) >= limit:
                    break
            if len(results) >= limit:
                break
    return {
        "results": results,
        "count": len(results),
        "truncated": len(results) >= limit,
        "skipped_unreadable_or_excluded": skipped_dirs,
        "content_skipped_binary_or_large":
            content_skipped,
        "mode": "live-walk",
    }


# ------------------------------------------------------------------ #
# Opt-in SQLite index (metadata only)

def index_path():
    return _cfg.data_home() / "file-index.sqlite3"


def _connect():
    path = index_path()
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS files "
        "(path TEXT PRIMARY KEY, name TEXT, ext TEXT, "
        "size INTEGER, mtime REAL, is_dir INTEGER)")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_files_name "
        "ON files(name)")
    conn.commit()
    return conn


def index_status(enabled=None):
    state = _cfg.load_state()
    enabled = state.get("indexing_enabled", False) \
        if enabled is None else enabled
    path = index_path()
    count = None
    if path.is_file() and enabled:
        try:
            conn = _connect()
            row = conn.execute(
                "SELECT COUNT(*) FROM files").fetchone()
            count = row[0] if row else 0
            conn.close()
        except sqlite3.Error:
            count = None
    return {
        "enabled": bool(enabled),
        "indexed_files": count,
        "db": str(path) if path.is_file() else None,
        "roots": state.get("index_roots") or [],
        "exclusions": state.get("index_exclusions") or [],
        "detail": "indexing is opt-in, metadata-only, "
                  "and runs only when you rebuild it; "
                  "no background daemon" if enabled else
                  "indexing disabled (live walk search "
                  "only)",
    }


def rebuild_index(state=None, progress=None):
    state = state or _cfg.load_state()
    if not state.get("indexing_enabled"):
        raise SearchError(
            "indexing is disabled; enable it first "
            "(Dayo File Manager > Search settings)")
    roots = state.get("index_roots") or []
    exclusions = state.get("index_exclusions") or list(
        _cfg.DEFAULT_EXCLUSIONS)
    conn = _connect()
    conn.execute("DELETE FROM files")
    count = 0
    started = time.monotonic()
    for root in roots:
        root_path = Path(root)
        if not root_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(
                root_path):
            dirnames[:] = [
                d for d in dirnames
                if not default_excluded(
                    Path(dirpath, d), exclusions)]
            for name in filenames:
                full = Path(dirpath, name)
                try:
                    st = full.lstat()
                except OSError:
                    continue
                conn.execute(
                    "INSERT OR REPLACE INTO files VALUES "
                    "(?,?,?,?,?,?)",
                    (str(full), name,
                     full.suffix.lower().lstrip("."),
                     st.st_size, st.st_mtime, 0))
                count += 1
                if progress and count % 500 == 0:
                    progress(count)
    conn.commit()
    conn.close()
    audit.record("search.index_rebuild", f"{count} files")
    return {"indexed": count, "roots": roots,
            "elapsed_s": round(time.monotonic() - started, 2)}


def indexed_search(query=None, extension=None,
                   min_size=None, max_size=None,
                   state=None, limit=RESULT_CAP):
    state = state or _cfg.load_state()
    if not state.get("indexing_enabled"):
        raise SearchError(
            "indexing disabled; use live walk search "
            "or enable indexing")
    conn = _connect()
    clauses, params = [], []
    if query:
        clauses.append("name LIKE ?")
        params.append(f"%{query}%")
    if extension:
        exts = [e.lower().lstrip(".") for e in
                (extension if isinstance(extension,
                                         (list, tuple))
                 else [extension])]
        clauses.append(
            "ext IN (%s)" % ",".join("?" * len(exts)))
        params.extend(exts)
    if min_size is not None:
        clauses.append("size >= ?")
        params.append(int(min_size))
    if max_size is not None:
        clauses.append("size <= ?")
        params.append(int(max_size))
    sql = "SELECT path,name,ext,size,mtime,is_dir " \
          "FROM files"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " LIMIT ?"
    params.append(int(limit))
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    results = [{
        "path": r[0], "name": r[1], "extension": r[2],
        "size": r[3], "mtime": r[4],
        "is_dir": bool(r[5]),
    } for r in rows]
    return {"mode": "sqlite-index", "results": results,
            "count": len(results)}


def remember_search(text, state=None):
    state = state or _cfg.load_state()
    text = str(text or "").strip()
    if not text:
        return state.get("recent_searches") or []
    recent = [text] + [r for r in
                       (state.get("recent_searches") or [])
                       if r != text]
    state["recent_searches"] = recent[:20]
    _cfg.save_state(state)
    return state["recent_searches"]


def save_search(name, query, state=None):
    state = state or _cfg.load_state()
    saved = list(state.get("saved_searches") or [])
    saved = [s for s in saved if s.get("name") != name]
    saved.append({"name": str(name), "query": str(query)})
    state["saved_searches"] = saved
    _cfg.save_state(state)
    return saved


def suggestions(prefix, state=None):
    state = state or _cfg.load_state()
    pool = list(state.get("recent_searches") or []) + \
        [s.get("query", "") for s in
         (state.get("saved_searches") or [])]
    pref = str(prefix or "").lower()
    return [s for s in dict.fromkeys(pool)
            if s and s.lower().startswith(pref)][:10]
