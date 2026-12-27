"""Official Dayo application templates (Phase 20, SDK §5).

`dayo create <name> --template <id>` copies a template
tree into a new project, substituting the application
name/id, and writes a ready dayo.json. Generation is a
real filesystem operation; failures raise TemplateError
with the reason (unknown template, target exists, ...).
"""

import json
import re
import shutil
from pathlib import Path

from . import config as _cfg
from .manifest import ManifestError, validate_app_id

# template id -> (label, kind, language, stability, blurb)
TEMPLATES = {
    "basic-python-qt": (
        "Basic desktop application (Python + PyQt6)",
        "gui", "python", "stable",
        "Single-window Qt app: the Dayo starter."),
    "advanced-python-qt": (
        "Advanced desktop application (tabs, settings, status)",
        "gui", "python", "stable",
        "Multi-tab app with QSettings persistence."),
    "system-utility": (
        "System utility (CLI reporting real system info)",
        "cli", "python", "stable",
        "Command-line tool using the System Information API."),
    "settings-app": (
        "Settings application (form + persistence)",
        "gui", "python", "stable",
        "Preferences window backed by QSettings."),
    "media-app": (
        "Media application (external player detection)",
        "gui", "python", "stable",
        "Launches mpv/vlc when present; honest disabled "
        "state when absent."),
    "file-manager": (
        "File management application (native dialogs)",
        "gui", "python", "stable",
        "Directory chooser + listing over real files."),
    "notification-app": (
        "Notification-enabled application",
        "gui", "python", "stable",
        "Sends real desktop notifications via the SDK."),
    "ai-app": (
        "AI-powered application (Phase 17 hook)",
        "gui", "python", "experimental",
        "Chat UI gated on a real Dayo AI provider; never "
        "fakes answers."),
    "developer-tool": (
        "Developer tool (runs dayo doctor)",
        "gui", "python", "stable",
        "Environment diagnostics over the real toolchain."),
    "background-service": (
        "Background service (systemd user service)",
        "service", "python", "stable",
        "User service unit + worker loop skeleton."),
    "cpp-qt-basic": (
        "Basic desktop application (C++ + Qt 6)",
        "gui", "cpp", "experimental",
        "CMake Qt6 hello-world; needs qt6-base-dev."),
    "rust-basic": (
        "Basic application scaffold (Rust)",
        "gui", "rust", "experimental",
        "Cargo skeleton; rustc is not in the base image "
        "(doctor reports it)."),
}


class TemplateError(Exception):
    pass


def list_templates():
    base = _cfg.templates_dir()
    out = []
    for tid, (label, kind, lang, stability, blurb) in \
            sorted(TEMPLATES.items()):
        path = base / tid
        out.append({
            "id": tid, "label": label, "kind": kind,
            "language": lang, "stability": stability,
            "blurb": blurb, "present": path.is_dir(),
            "path": str(path),
        })
    return out


def _slug(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "app"


def _app_id_for(name, app_id=None):
    if app_id:
        if not validate_app_id(app_id):
            raise TemplateError(
                f"app_id {app_id!r} is not reverse-DNS "
                f"(e.g. org.example.MyApp)")
        return app_id
    words = re.findall(r"[A-Za-z0-9]+", name)
    proper = "".join(w[:1].upper() + w[1:] for w in words) \
        or "App"
    return f"org.dayoos.{proper}"


def create_project(name, template_id="basic-python-qt",
                   dest_parent=".", app_id=None):
    """Generate a new project from a template.

    Substitutions: {{APP_NAME}}, {{APP_ID}}, {{SLUG}} in
    text files; dayo.json app_id/name are rewritten to the
    requested values when they differ from the template's.
    """
    if template_id not in TEMPLATES:
        raise TemplateError(
            f"unknown template {template_id!r} (see "
            f"`dayo create --list`)")
    source = _cfg.templates_dir() / template_id
    if not source.is_dir():
        raise TemplateError(
            f"template payload missing on this install: "
            f"{source} (is dayoos-sdk installed?)")
    slug = _slug(name)
    dest = Path(dest_parent) / slug
    if dest.exists():
        raise TemplateError(
            f"destination already exists: {dest}")
    resolved_id = _app_id_for(name, app_id)
    shutil.copytree(source, dest)
    substitutions = {
        "{{APP_NAME}}": name,
        "{{APP_ID}}": resolved_id,
        "{{SLUG}}": slug,
    }
    # Substitute placeholders in file/dir names first
    # (e.g. resources/{{SLUG}}.service -> resources/myapp.service).
    for path in sorted(dest.rglob("*"),
                       key=lambda p: len(str(p)), reverse=True):
        if "{{" in path.name:
            new_name = path.name
            for key, value in substitutions.items():
                new_name = new_name.replace(key, value)
            path.rename(path.with_name(new_name))
    for path in dest.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        new = text
        for key, value in substitutions.items():
            new = new.replace(key, value)
        if new != text:
            path.write_text(new)
    # Rewrite dayo.json identity fields from the request.
    dayo_json = dest / "dayo.json"
    if dayo_json.is_file():
        try:
            data = json.loads(dayo_json.read_text())
            data["app_id"] = resolved_id
            data["name"] = name
            dayo_json.write_text(
                json.dumps(data, indent=2) + "\n")
        except (OSError, ValueError) as exc:
            raise TemplateError(
                f"generated dayo.json unreadable: {exc}")
    return {"created": True, "path": str(dest),
            "template": template_id, "app_id": resolved_id,
            "slug": slug,
            "detail": f"project '{name}' created from "
                      f"{template_id} at {dest} — run "
                      f"`dayo validate {slug}` then "
                      f"`dayo build {slug}`"}
