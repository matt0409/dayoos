"""Studio engine façade (Phase 28).

Template discovery merges Phase 20 SDK templates
(delegated) with Studio visual templates (shipped
under usr/share/dayoos-studio/templates). Creation
routes SDK templates to `dayo_sdk.templates` and
visual templates to a local copy+substitute that
mirrors the SDK's placeholder rules. Everything else
(build/run/package/git/AI) delegates to its module.
"""

import json
import re
import shutil
import sys
from pathlib import Path

from . import (aiassist, audit, buildrun, config as _cfg,
               designer, editor, extensions, gitops,
               packaging, sdkaccess, workspace)

ENGINE_NAME = "dayo-studio"
ENGINE_VERSION = "1.0.0"

STUDIO_TEMPLATES = ("visual-qt-app",
                    "visual-settings-app",
                    "visual-file-utility")


class StudioError(Exception):
    pass


def _templates_root():
    here = Path(__file__).resolve()
    candidates = [
        Path("/usr/share/dayoos-studio/templates"),
        here.parents[4] / "share" / "dayoos-studio"
        / "templates",
    ]
    for cand in candidates:
        if cand.is_dir():
            return cand
    return candidates[1]


def list_templates():
    out = []
    try:
        out.extend(sdkaccess.list_templates())
    except sdkaccess.SdkUnavailable as exc:
        out.append({"id": None, "name": None,
                    "description": f"SDK templates "
                                   f"unavailable: {exc}",
                    "source": "dayo-sdk"})
    root = _templates_root()
    for tid in STUDIO_TEMPLATES:
        tdir = root / tid
        if not tdir.is_dir():
            continue
        manifest = {}
        mpath = tdir / "dayo.json"
        if mpath.is_file():
            try:
                manifest = json.loads(
                    mpath.read_text())
            except (OSError, ValueError):
                manifest = {}
        out.append({
            "id": tid,
            "name": manifest.get("name", tid),
            "description": manifest.get("summary", ""),
            "source": "dayo-studio",
            "visual": True,
        })
    return {"templates": out, "count": len(out),
            "templates_root": str(root)}


def _slug(name):
    slug = re.sub(r"[^a-z0-9]+", "-",
                  str(name).lower()).strip("-")
    return slug or "app"


def _app_id_for(name, app_id=None):
    if app_id:
        return app_id
    slug = _slug(name).replace("-", "")
    slug = slug[:1].upper() + slug[1:] if slug else "App"
    return f"org.dayostudio.{slug}"


def create_project(name, template_id=None,
                   dest_parent=".", app_id=None):
    template_id = template_id \
        or _cfg.load_state().get("default_template") \
        or "visual-qt-app"
    dest_root = Path(dest_parent).expanduser()
    dest_root.mkdir(parents=True, exist_ok=True)
    if template_id in STUDIO_TEMPLATES:
        result = _create_studio_project(
            name, template_id, dest_root, app_id)
        result["via"] = "dayo-studio-template"
        return result
    try:
        created = sdkaccess.create_project(
            name, template_id, dest_root,
            app_id=app_id)
        root = Path(created) \
            if isinstance(created, (str, Path)) \
            else dest_root / _slug(name)
        _cfg.remember_project(root)
        audit.record("project.create", str(root),
                     template=template_id)
        return {"created": str(root),
                "template": template_id,
                "via": "dayo-sdk"}
    except sdkaccess.SdkUnavailable as exc:
        raise StudioError(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise StudioError(
            f"SDK project creation failed: {exc}") \
            from exc


def _create_studio_project(name, template_id,
                           dest_parent, app_id):
    source = _templates_root() / template_id
    if not source.is_dir():
        raise StudioError(
            f"studio template missing: {source}")
    slug = _slug(name)
    dest = dest_parent / slug
    if dest.exists():
        raise StudioError(
            f"destination already exists: {dest}")
    resolved_id = _app_id_for(name, app_id)
    shutil.copytree(source, dest)
    substitutions = {
        "{{APP_NAME}}": name,
        "{{APP_ID}}": resolved_id,
        "{{SLUG}}": slug,
    }
    for path in sorted(dest.rglob("*"), reverse=True):
        if path.is_file():
            try:
                text = path.read_text()
            except (OSError, UnicodeDecodeError):
                continue
            new = text
            for key, value in substitutions.items():
                new = new.replace(key, value)
            if new != text:
                path.write_text(new)
    if (dest / designer.DESIGN_FILE).is_file():
        # placeholder substitution changed generated files;
        # regenerate from the substituted design so the
        # checksum sidecar matches what ships in the project
        design = designer.load_design(dest)
        ui_path, ui_name = designer.generated_target(
            dest, design)
        block = None
        if ui_path.is_file():
            block = designer.extract_user_block(
                ui_path.read_text(errors="replace"))
            ui_path.unlink()
        sidecar = dest / "src" / designer.SIDECAR_FILE
        if sidecar.is_file():
            sidecar.unlink()
        designer.generate_to_project(
            dest, design=design, user_block=block)
    _cfg.remember_project(dest)
    audit.record("project.create", str(dest),
                 template=template_id)
    return {"created": str(dest),
            "template": template_id}


def open_project(project_dir):
    info = workspace.load_manifest(project_dir)
    root = info["root"]
    _cfg.remember_project(root)
    validation = None
    try:
        validation = sdkaccess.validate_project(root)
    except Exception as exc:  # noqa: BLE001
        validation = {"valid": None,
                      "detail": str(exc)}
    return {
        "root": root,
        "manifest": info.get("manifest"),
        "is_dayo_project": info.get("is_dayo_project"),
        "validation": validation,
        "design": designer.load_design(root)
        if (Path(root) / designer.DESIGN_FILE)
        .is_file() else None,
        "build_system": buildrun.detect_build_system(
            root),
    }


def studio_info():
    info = {"engine": ENGINE_NAME,
            "version": ENGINE_VERSION,
            "sdk_available": sdkaccess.available()}
    try:
        info["sdk"] = sdkaccess.sdk_info()
    except Exception as exc:  # noqa: BLE001
        info["sdk_detail"] = str(exc)
    try:
        info["doctor"] = sdkaccess.doctor()
    except Exception as exc:  # noqa: BLE001
        info["doctor_detail"] = str(exc)
    return info


def start_session(project_dir):
    """Supervised run session for the GUI."""
    root = workspace.project_root(project_dir)
    manifest = workspace.load_manifest(root) \
        .get("manifest") or {}
    entry_rel = manifest.get("entry_point", "")
    entry = root / entry_rel if entry_rel else None
    if not entry or not entry.is_file():
        raise StudioError(
            f"entry point missing: {entry_rel!r}")
    if entry.suffix == ".py":
        argv = [sys.executable, str(entry)]
    else:
        argv = [str(entry)]
    return buildrun.RunSession(root, argv)


def handle_intent(text, project_dir=None):
    low = (text or "").lower()
    if "explain" in low and project_dir:
        root = Path(project_dir)
        src = root / "src" / "main.py"
        if src.is_file():
            return {"intent": "explain_code",
                    **aiassist.explain_code(
                        src.read_text(errors="replace"),
                        "src/main.py")}
    if "permission" in low and project_dir:
        return {"intent": "review_permissions",
                **aiassist.review_permissions_plain(
                    project_dir)}
    if "test" in low and project_dir:
        root = Path(project_dir)
        src = root / "src" / "main.py"
        if src.is_file():
            return {"intent": "scaffold_tests",
                    **aiassist.scaffold_tests(
                        src.read_text(errors="replace"),
                        "main")}
    if "error" in low:
        return {"intent": "explain_error",
                **aiassist.explain_build_error(text)}
    if "template" in low:
        return {"intent": "list_templates",
                **list_templates()}
    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'list templates', "
                      "'explain this code' (in a "
                      "project), 'review permissions', "
                      "'scaffold tests', 'explain this "
                      "error: <output>'"}
