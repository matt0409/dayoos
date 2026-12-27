"""File/Storage engine façade (Phase 26).

Coordinates browsing/search/storage/disks/archives/
preview/permissions/netstore and AI intents. Read-only
intents run on the live filesystem; anything mutating
needs explicit confirmation from the caller (GUI dialog
or CLI --yes). AI explanations never execute changes.
"""

import json
import re
import time
from pathlib import Path

from . import (archives, audit, config as _cfg, disks,
               netstore, ops, preview, search as _search,
               storage)

ENGINE_NAME = "dayo-files"
ENGINE_VERSION = "1.0.0"
GiB = 1024 ** 3


def overview():
    vols = storage.volumes()
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "volumes": vols,
        "low_space_warnings": storage.low_space_warnings(
            vols),
        "devices": storage.devices(),
        "trash": ops.list_trash(),
        "index": _search.index_status(),
        "network_locations": netstore.location_status(),
        "cloud": netstore.cloud_visibility(),
        "backups": netstore.backup_visibility(),
        "disk_tools": {
            tool: __import__("shutil").which(tool)
            is not None
            for tool in ("lsblk", "udisksctl", "parted",
                         "smartctl", "nvme", "mkfs.ext4",
                         "fsck", "7z", "zstd")},
        "detail": "volumes from statvfs, devices from "
                  "lsblk, mounts from /proc/mounts — all "
                  "live; absent tools reported, not "
                  "simulated",
    }


def analyze(root=None):
    root = Path(root) if root else Path.home()
    usage = storage.disk_usage_tree(root)
    largest = storage.largest_files(root, limit=20)
    return {
        "root": str(root), "usage": usage,
        "largest_files": largest["files"],
        "largest_errors": largest["errors"],
        "cleanup_preview": storage.cleanup_candidates(),
        "disk_space": storage.volume_info(
            str(root)) if root.exists() else None,
    }


_SIZE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(GB|MB|TB|GiB|MiB)", re.IGNORECASE)


def _parse_size(text):
    m = _SIZE_RE.search(text or "")
    if not m:
        return None
    value = float(m.group(1))
    unit = m.group(2).lower()
    mult = {"gb": GiB, "gib": GiB, "mb": 1024 ** 2,
            "mib": 1024 ** 2, "tb": 1024 ** 4}[unit]
    return int(value * mult)


def _recent_documents(limit=20, root=None):
    base = Path(root) if root else Path.home()
    found = []
    for dirpath, dirnames, filenames in _walk_docs(base):
        for name in filenames:
            full = Path(dirpath, name)
            try:
                if full.is_symlink():
                    continue
                st = full.stat()
            except OSError:
                continue
            found.append({"path": str(full),
                          "mtime": st.st_mtime,
                          "size": st.st_size})
    found.sort(key=lambda r: r["mtime"], reverse=True)
    return found[:limit]


def _walk_docs(base):
    import os
    docs = _cfg.xdg_user_dirs().get("Documents", base)
    roots = [docs] if docs.is_dir() else [base]
    for root in roots:
        yield from os.walk(root)


def explain_fs_error(text):
    low = (text or "").lower()
    table = [
        ("no space left", "The filesystem is full. Free "
         "space (Storage Center > Cleanup preview) or "
         "choose another destination; Dayo will not "
         "delete your files to make room."),
        ("permission denied", "Your user lacks rights "
         "for this path. Check ownership/permissions "
         "(File Manager > Properties) — do not chmod "
         "system directories."),
        ("read-only file system", "The volume is mounted "
         "read-only (removable media protection, errors, "
         "or NTFS without ntfs-3g). Writes will keep "
         "failing until it is remounted read-write."),
        ("input/output error", "The device reported an "
         "I/O error — possible failing media/cable. "
         "Back up important files now and check SMART "
         "health (Storage Center) before repairs."),
        ("file exists", "The target name is taken. "
         "Dayo copy/move never overwrites silently — "
         "rename or auto-rename explicitly."),
        ("is a directory", "Expected a file but found "
         "a folder (or vice versa). Adjust the operation "
         "type."),
        ("too many levels of symbolic links", "A symlink "
         "loop exists on this path; remove/repair the "
         "looping link."),
    ]
    for needle, explanation in table:
        if needle in low:
            return {"matched": needle,
                    "explanation": explanation,
                    "note": "explanation only — no "
                            "automatic repair was run"}
    return {"matched": None,
            "explanation": "Unrecognized error text. "
                           "Check the path, free space "
                           "and permissions, then retry "
                           "the exact operation to "
                           "capture the full message.",
            "note": "explanation only"}


def handle_intent(text, confirm=False):
    low = (text or "").lower()
    home = Path.home()
    if "largest" in low:
        m = _SIZE_RE.search(text)
        result = storage.largest_files(home, limit=20)
        return {"intent": "largest_files",
                "executed": True, **result,
                "filter_note": f"size threshold in "
                f"request parsed: {_parse_size(text)} "
                f"bytes" if m else None}
    if "duplicate" in low:
        root = home
        m = re.search(r"in\s+(\S+)", text)
        if m and Path(m.group(1)).is_dir():
            root = Path(m.group(1))
        return {"intent": "duplicates", "executed": True,
                **storage.find_duplicates(root)}
    if "storage usage" in low or "analyze" in low:
        return {"intent": "storage_analysis",
                "executed": True, **analyze(home)}
    if "disk space" in low or "available" in low:
        vols = storage.volumes()
        return {"intent": "disk_space",
                "executed": True, "volumes": vols,
                "low_space_warnings":
                storage.low_space_warnings(vols)}
    if "old files" in low:
        target = _cfg.xdg_user_dirs().get(
            "Downloads", home / "Downloads")
        m = re.search(r"(\d+)\s*(day|month|year)", low)
        days = 365
        if m:
            n = int(m.group(1))
            days = n * (30 if m.group(2) == "month"
                        else 365 if m.group(2) == "year"
                        else 1)
        return {"intent": "old_files",
                "executed": True,
                **storage.old_files(
                    str(target), older_than_days=days)}
    if "recent" in low and ("document" in low
                            or "modified" in low):
        return {"intent": "recent_documents",
                "executed": True,
                "files": _recent_documents()}
    if "larger than" in low:
        threshold = _parse_size(text)
        if threshold is None:
            return {"intent": "large_files",
                    "executed": False,
                    "detail": "give a size like "
                              "'larger than 1 GB'"}
        return {"intent": "large_files",
                "executed": True, "threshold_bytes":
                threshold,
                **storage.largest_files(
                    home, limit=50,
                    min_size=threshold)}
    if "explain" in low:
        return {"intent": "explain", "executed": False,
                **explain_fs_error(text)}
    if ("delete" in low or "clean" in low) \
            and "duplicate" not in low:
        return {"intent": "cleanup_preview",
                "executed": True,
                **storage.cleanup_candidates()}
    if "status" in low or "overview" in low:
        return {"intent": "status", "executed": True,
                "overview": overview()}
    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'find my largest "
                      "files', 'show files larger than "
                      "1 GB', 'find duplicate files', "
                      "'analyze my storage usage', "
                      "'show my available disk space', "
                      "'find old files in Downloads', "
                      "'find my recently modified "
                      "documents', 'explain this "
                      "filesystem error: <message>'"}


def explain_with_ai(topic, payload, language=""):
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_ai import engine as ai  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider "
                              "enabled — built-in "
                              "explanations available "
                              "via intents"}
        lang_note = (f" Respond in {language}."
                     if language else "")
        prompt = (
            f"Explain this Dayo OS storage/files "
            f"{topic} in simple language.{lang_note} "
            f"Recommend only safe, reversible steps; "
            f"never suggest deleting personal files "
            f"without review:\n"
            + json.dumps(payload, default=str)[:3000])
        result = assistant.ask(prompt)
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer")
                      or result.get("text")
                      or result.get("content") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "language": language or "model default",
                "note": "AI text only — no file was "
                        "changed."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}
