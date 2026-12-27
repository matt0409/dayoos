"""File synchronization engine (Phase 21, §7/§15).

Three-way merge over content hashes:
local vs remote vs last-sync state. Rules (never unsafe):

- equal hashes          → synced
- only one side changed → propagate that side
- both changed / both new-and-different → CONFLICT:
  both versions preserved (conflict copy), resolution is
  an explicit user choice (keep-local / keep-remote /
  keep-both-as-copy default at plan time)
- local file missing, remote unchanged → propagate delete
  to remote (logged); remote modified instead → conflict
  (remote kept, reported; local NOT resurrected silently)
- remote missing → re-upload local (local files are NEVER
  deleted by sync)

State lives in data_home/sync-state.json; an offline queue
(data_home/sync-queue.json) persists failed/unrun items so
reconnection resumes them. Every run appends to history
and the audit log. Paused sync refuses to run.
"""

import hashlib
import json
import time
from pathlib import Path

from . import audit, config as _cfg, devices as _devices
from .providers import ProviderError

_SKIP_DIRS = {".dayosync", "__pycache__", ".git"}


class SyncError(Exception):
    pass


def _state_path():
    return _cfg.data_home() / "sync-state.json"


def _queue_path():
    return _cfg.data_home() / "sync-queue.json"


def _history_path():
    return _cfg.data_home() / "sync-history.jsonl"


def load_state():
    path = _state_path()
    if path.is_file():
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            pass
    return {"files": {}, "last_sync": None}


def save_state(state):
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(path)


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_local(root, folders=None, max_file_mb=512):
    """{rel: {hash, size}} for local files under folders."""
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise SyncError(f"local sync root missing: {root}")
    bases = [root / f for f in (folders or [""])] or [root]
    out, skipped = {}, []
    limit = max_file_mb * 1024 * 1024
    for base in bases:
        if not base.exists():
            continue
        candidates = [base] if base.is_file() else \
            [p for p in base.rglob("*") if p.is_file()]
        for path in candidates:
            if any(part in _SKIP_DIRS
                   for part in path.parts):
                continue
            rel = str(path.relative_to(root))
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size > limit:
                skipped.append({"path": rel,
                                "reason": f"over {max_file_mb} MB limit"})
                continue
            out[rel] = {"hash": hash_file(path), "size": size}
    return {"files": out, "skipped": skipped}


def scan_remote(provider, folders=None):
    out = {}
    wanted = folders or [""]
    for entry in provider.list_files():
        rel = entry["path"]
        if wanted != [""] and not any(
                rel == f or rel.startswith(f.rstrip("/") + "/")
                for f in wanted):
            continue
        try:
            data = provider.read(rel)
        except ProviderError:
            continue
        out[rel] = {"hash": hash_bytes(data),
                    "size": len(data)}
    return {"files": out}


def plan(local_files, remote_files, state_files):
    """Three-way plan. Each item: {path, action, reason}."""
    items = []
    paths = sorted(set(local_files) | set(remote_files)
                   | set(state_files))
    for rel in paths:
        local = (local_files.get(rel) or {}).get("hash")
        remote = (remote_files.get(rel) or {}).get("hash")
        base = (state_files.get(rel) or {}).get("hash")
        if local is not None and remote is not None:
            if local == remote:
                items.append({"path": rel, "action": "synced",
                              "reason": "hashes equal"})
            elif base == local:
                items.append({"path": rel, "action": "download",
                              "reason": "only remote changed"})
            elif base == remote:
                items.append({"path": rel, "action": "upload",
                              "reason": "only local changed"})
            else:
                items.append({"path": rel, "action": "conflict",
                              "reason": "both sides changed "
                                        "since last sync (or "
                                        "both new, different)"})
        elif local is not None:  # remote missing
            if base is not None and base == local:
                items.append({"path": rel, "action": "upload",
                              "reason": "remote copy missing "
                                        "— restoring from local "
                                        "(local files are never "
                                        "deleted by sync)"})
            elif base is not None:
                items.append({"path": rel, "action": "upload",
                              "reason": "local changed, remote "
                                        "missing — uploading"})
            else:
                items.append({"path": rel, "action": "upload",
                              "reason": "new local file"})
        elif remote is not None:  # local missing
            if base is None:
                items.append({"path": rel, "action": "download",
                              "reason": "new remote file"})
            elif base == remote:
                items.append({"path": rel, "action": "delete-remote",
                              "reason": "deleted locally, remote "
                                        "unchanged — propagating "
                                        "delete (logged)"})
            else:
                items.append({"path": rel, "action": "conflict",
                              "reason": "deleted locally but "
                                        "changed remotely — "
                                        "remote kept, attention "
                                        "needed"})
    return items


def _conflict_rel(rel):
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    device = _devices.this_device()["name"].replace(" ", "-")
    path = Path(rel)
    name = f"{path.stem}.conflict-{device}-{stamp}{path.suffix}"
    return str(path.parent / name) if str(path.parent) \
        else name


def execute(plan_items, local_root, provider, *,
            resolutions=None, config=None, dry_run=False):
    """Apply a plan. resolutions: {relpath: keep-local|keep-remote|keep-both}.
    Conflict default at execute time: keep-both (remote copied
    aside locally, then local uploaded; both originals preserved).
    Returns per-item results; failures are recorded, not fatal
    to the rest of the run."""
    resolutions = resolutions or {}
    root = Path(local_root).expanduser().resolve()
    state = load_state()
    new_state = {"files": dict(state["files"]),
                 "last_sync": state.get("last_sync")}
    results = []
    for item in plan_items:
        rel, action = item["path"], item["action"]
        try:
            outcome = _apply(item, root, provider, resolutions,
                             new_state, dry_run)
            results.append({"path": rel, "action": action,
                            **outcome})
        except (ProviderError, OSError, SyncError) as exc:
            results.append({"path": rel, "action": action,
                            "ok": False,
                            "error": str(exc)[:300]})
            _enqueue({"path": rel, "action": action,
                      "reason": item.get("reason", "")})
    if not dry_run:
        new_state["last_sync"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        save_state(new_state)
        _devices.note_sync()
        _record_history(results)
        audit.record("sync.run",
                     f"{sum(1 for r in results if r.get('ok'))}"
                     f"/{len(results)} applied",
                     dry_run=False)
    return {"results": results,
            "applied": sum(1 for r in results if r.get("ok")),
            "failed": sum(1 for r in results
                          if not r.get("ok")),
            "dry_run": dry_run}


def _apply(item, root, provider, resolutions, new_state, dry):
    rel, action = item["path"], item["action"]
    local_path = root / rel
    state_files = new_state["files"]
    if action == "synced":
        # Refresh state hash/size from local truth.
        if local_path.is_file():
            state_files[rel] = {
                "hash": hash_file(local_path),
                "size": local_path.stat().st_size}
        return {"ok": True, "note": "already in sync"}
    if action == "upload":
        data = local_path.read_bytes()
        if not dry:
            provider.write(rel, data)
        state_files[rel] = {"hash": hash_bytes(data),
                            "size": len(data)}
        return {"ok": True, "bytes": len(data)}
    if action == "download":
        data = provider.read(rel)
        if not dry:
            local_path.parent.mkdir(parents=True,
                                    exist_ok=True)
            tmp = local_path.with_suffix(
                local_path.suffix + ".dayotmp")
            tmp.write_bytes(data)
            tmp.replace(local_path)
        state_files[rel] = {"hash": hash_bytes(data),
                            "size": len(data)}
        return {"ok": True, "bytes": len(data)}
    if action == "delete-remote":
        if not dry:
            provider.delete(rel)
        state_files.pop(rel, None)
        return {"ok": True, "note": "remote delete propagated"}
    if action == "conflict":
        choice = resolutions.get(rel, "keep-both")
        return _resolve_conflict(rel, choice, root, provider,
                                 state_files, dry)
    return {"ok": False, "note": f"unknown action {action}"}


def _resolve_conflict(rel, choice, root, provider, state_files,
                      dry):
    local_path = root / rel
    if choice == "keep-local":
        # Preserve remote first, then upload local.
        remote_data = provider.read(rel)
        copy_rel = _conflict_rel(rel)
        if not dry:
            provider.write(copy_rel, remote_data)
        local_data = local_path.read_bytes() \
            if local_path.is_file() else b""
        if local_path.is_file():
            if not dry:
                provider.write(rel, local_data)
            state_files[rel] = {"hash": hash_bytes(local_data),
                                "size": len(local_data)}
        else:
            # Local deletion wins only by explicit choice:
            # remote copy preserved above, then delete remote.
            if not dry:
                provider.delete(rel)
            state_files.pop(rel, None)
        return {"ok": True, "resolution": choice,
                "preserved_remote_as": copy_rel}
    if choice == "keep-remote":
        if local_path.is_file():
            copy_rel = _conflict_rel(rel)
            if not dry:
                local_path.with_name(
                    Path(copy_rel).name).write_bytes(
                        local_path.read_bytes())
        else:
            copy_rel = None
        remote_data = provider.read(rel)
        if not dry:
            local_path.parent.mkdir(parents=True,
                                    exist_ok=True)
            local_path.write_bytes(remote_data)
        state_files[rel] = {"hash": hash_bytes(remote_data),
                            "size": len(remote_data)}
        return {"ok": True, "resolution": choice,
                "preserved_local_as": copy_rel}
    # keep-both (default): remote preserved as a local conflict
    # copy; local then uploaded so both sides converge, with
    # NOTHING lost.
    remote_data = provider.read(rel)
    copy_rel = _conflict_rel(rel)
    if not dry:
        copy_path = root / copy_rel
        copy_path.parent.mkdir(parents=True, exist_ok=True)
        copy_path.write_bytes(remote_data)
    if local_path.is_file():
        local_data = local_path.read_bytes()
        if not dry:
            provider.write(rel, local_data)
        state_files[rel] = {"hash": hash_bytes(local_data),
                            "size": len(local_data)}
        return {"ok": True, "resolution": "keep-both",
                "preserved_remote_as": copy_rel}
    # Local deleted + remote changed: keep-both restores the
    # remote content locally (nothing deleted anywhere).
    if not dry:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(remote_data)
    state_files[rel] = {"hash": hash_bytes(remote_data),
                        "size": len(remote_data)}
    return {"ok": True, "resolution": "keep-both",
            "preserved_remote_as": copy_rel,
            "note": "remote version restored locally; "
                    "nothing was deleted"}


def _enqueue(entry):
    path = _queue_path()
    queue = []
    if path.is_file():
        try:
            queue = json.loads(path.read_text())
        except (OSError, ValueError):
            queue = []
    queue.append({**entry,
                  "queued_at": time.strftime(
                      "%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(queue, indent=2) + "\n")


def pending_queue():
    path = _queue_path()
    if path.is_file():
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return []
    return []


def clear_queue():
    path = _queue_path()
    if path.exists():
        path.unlink()
    return {"cleared": True}


def _record_history(results):
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime()),
             "results": results}
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


def history(limit=20):
    path = _history_path()
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))


def run_sync(config=None, provider=None, *,
             resolutions=None, dry_run=False):
    """Full cycle: scan → plan → execute. Refuses when sync
    is disabled/paused (offline-first: local state intact)."""
    cfg = config or _cfg.load_config()
    sync_cfg = cfg.get("sync") or {}
    if not sync_cfg.get("enabled"):
        return {"ran": False,
                "reason": "file sync disabled in config "
                          "(enable in Cloud Manager → Sync)"}
    if sync_cfg.get("paused"):
        return {"ran": False,
                "reason": "sync paused — resume to continue"}
    from .providers import make_provider
    prov = provider or make_provider(cfg)
    root = sync_cfg.get("local_root", "")
    if not root:
        return {"ran": False,
                "reason": "sync.local_root not configured"}
    folders = sync_cfg.get("folders") or [""]
    local_scan = scan_local(root, folders,
                            sync_cfg.get("max_file_mb", 512))
    try:
        remote_scan = scan_remote(prov, folders)
    except ProviderError as exc:
        audit.record("sync.offline", str(exc)[:200])
        return {"ran": False, "offline": True,
                "reason": f"provider unreachable ({exc}); "
                          f"operations stay queued — local "
                          f"files are unaffected"}
    planned = plan(local_scan["files"],
                   remote_scan["files"],
                   load_state()["files"])
    result = execute(planned, root, prov,
                     resolutions=resolutions, config=cfg,
                     dry_run=dry_run)
    return {"ran": True, "skipped": local_scan["skipped"],
            "plan": planned, **result}
