"""Studio extension manifests (Phase 28 §13).

Extensions are declarative manifest packages
(`extension.json`: id, name, version, kind,
permissions, entry description). Installation copies
the manifest into the user's Studio extensions dir
only after explicit permission review; enable/disable
flips local state. **No extension code is executed by
Studio v1** — kinds that would run code are reported
as declared-but-not-run, honestly. Untrusted extensions
never receive shell access through Studio.
"""

import json
import re
import shutil
from pathlib import Path

from . import audit, config as _cfg, sdkaccess

_ID_RE = re.compile(
    r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)+$")
KINDS = ("templates", "components", "formatters",
         "debuggers", "builders", "themes", "language")


class ExtensionError(Exception):
    pass


def extensions_dir():
    return _cfg.data_home() / "extensions"


def validate_manifest(data):
    errors, warnings = [], []
    if not isinstance(data, dict):
        return {"valid": False,
                "errors": ["manifest must be an object"],
                "warnings": []}
    ext_id = data.get("id", "")
    if not _ID_RE.match(str(ext_id)):
        errors.append(
            f"id {ext_id!r} must look like "
            f"'org.example.ext' (dotted, lowercase)")
    if not data.get("name"):
        errors.append("missing name")
    if not data.get("version"):
        errors.append("missing version")
    kind = data.get("kind", "")
    if kind not in KINDS:
        errors.append(
            f"kind {kind!r} must be one of "
            f"{', '.join(KINDS)}")
    permissions = data.get("permissions") or []
    try:
        result = sdkaccess.validate_permissions(
            permissions)
        errors.extend(result.get("errors") or [])
        warnings.extend(result.get("warnings") or [])
    except sdkaccess.SdkUnavailable:
        warnings.append(
            "SDK permission validator unavailable; "
            "review permissions manually")
    if data.get("executes_code"):
        warnings.append(
            "declares executes_code: Studio v1 does "
            "NOT run extension code; manifest stored "
            "for review only")
    return {"valid": not errors, "errors": errors,
            "warnings": warnings}


def install_extension(manifest_path, confirm=False,
                      confirm_permissions=False):
    source = Path(manifest_path)
    if not source.is_file():
        raise ExtensionError(
            f"manifest missing: {manifest_path}")
    try:
        data = json.loads(source.read_text())
    except (OSError, ValueError) as exc:
        raise ExtensionError(
            f"manifest unreadable: {exc}") from exc
    check = validate_manifest(data)
    if not check["valid"]:
        raise ExtensionError(
            "invalid extension manifest: "
            + "; ".join(check["errors"]))
    if not confirm:
        raise ExtensionError(
            "installing an extension requires "
            "confirmation")
    if (data.get("permissions") or []) \
            and not confirm_permissions:
        raise ExtensionError(
            "extension declares permissions "
            f"{data.get('permissions')}; review them "
            f"and pass confirm_permissions=True")
    dest_dir = extensions_dir() / str(data["id"])
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "extension.json"
    dest.write_text(json.dumps(data, indent=2) + "\n")
    # copy a bundled payload dir when present alongside
    payload_src = source.parent / "payload"
    if payload_src.is_dir():
        shutil.copytree(payload_src,
                        dest_dir / "payload",
                        dirs_exist_ok=True)
    audit.record("extension.install",
                 str(data["id"]),
                 permissions=data.get("permissions") or [])
    return {"installed": str(data["id"]),
            "path": str(dest),
            "enabled": True,
            "executes_code": bool(
                data.get("executes_code")),
            "note": "manifest stored; Studio v1 does "
                    "not execute extension code"}


def list_extensions(state=None):
    state = state or _cfg.load_state()
    toggles = state.get("extensions") or {}
    out = []
    base = extensions_dir()
    if base.is_dir():
        for manifest in sorted(base.glob("*/extension.json")):
            try:
                data = json.loads(
                    manifest.read_text())
            except (OSError, ValueError):
                continue
            ext_id = data.get("id", manifest.parent.name)
            out.append({
                "id": ext_id,
                "name": data.get("name"),
                "version": data.get("version"),
                "kind": data.get("kind"),
                "permissions":
                data.get("permissions") or [],
                "executes_code": bool(
                    data.get("executes_code")),
                "enabled": toggles.get(ext_id, True),
                "path": str(manifest.parent),
            })
    return {"extensions": out,
            "count": len(out),
            "note": "extension code is not executed "
                    "by Studio v1 (declarative only)"}


def set_enabled(ext_id, enabled, state=None):
    state = state or _cfg.load_state()
    toggles = dict(state.get("extensions") or {})
    toggles[str(ext_id)] = bool(enabled)
    state["extensions"] = toggles
    _cfg.save_state(state)
    audit.record("extension.toggle", str(ext_id),
                 enabled=bool(enabled))
    return {"id": str(ext_id), "enabled": bool(enabled)}
