"""Dayo application manifest (Phase 20, SDK §8).

Canonical published manifest = **AppStream metainfo**
(`<app-id>.metainfo.xml`), generated and validated by this
module from the developer-authored `dayo.json`. The
`.desktop` entry is generated and validated the same way.
Nothing here invents a competing published format.
"""

import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from . import permissions as _perms

_APP_ID_RE = re.compile(
    r"^[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+)+$")
_VERSION_RE = re.compile(r"^\d+(\.\d+)*([-.+].*)?$")
_LICENSES_KNOWN = {
    "MIT", "Apache-2.0", "GPL-2.0-only", "GPL-2.0-or-later",
    "GPL-3.0-only", "GPL-3.0-or-later", "LGPL-2.1-only",
    "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later",
    "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0",
    "CC0-1.0",
}
_KINDS = ("gui", "cli", "service")
_ARCHES = ("x86_64", "aarch64", "any")


class ManifestError(Exception):
    pass


def validate_app_id(app_id):
    return bool(app_id and _APP_ID_RE.match(app_id))


def load_dayofile(project_dir):
    import json
    path = Path(project_dir) / "dayo.json"
    if not path.is_file():
        raise ManifestError(f"dayo.json not found in "
                            f"{project_dir}")
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise ManifestError(f"dayo.json unreadable: {exc}")


def validate_dayofile(data):
    """Structural + policy validation of dayo.json.

    Returns {errors, warnings, valid}. Errors block
    packaging; warnings are review notes."""
    errors, warnings = [], []
    if not isinstance(data, dict):
        return {"errors": ["dayo.json must be a JSON object"],
                "warnings": [], "valid": False}
    app_id = data.get("app_id", "")
    if not validate_app_id(app_id):
        errors.append(
            f"app_id {app_id!r} must look like "
            f"'org.example.App' (reverse-DNS, starts with a "
            f"letter, at least one dot)")
    for field in ("name", "version", "summary", "license",
                  "entry_point"):
        if not data.get(field):
            errors.append(f"missing required field: {field}")
    version = str(data.get("version", ""))
    if version and not _VERSION_RE.match(version):
        errors.append(f"version {version!r} does not look "
                      f"like a numeric version (1.2.3)")
    license_id = data.get("license", "")
    if license_id and license_id not in _LICENSES_KNOWN:
        warnings.append(
            f"license {license_id!r} is not a well-known "
            f"SPDX id; catalog listing needs a recognized "
            f"license")
    kind = data.get("kind", "gui")
    if kind not in _KINDS:
        errors.append(f"kind {kind!r} must be one of "
                      f"{_KINDS}")
    arches = data.get("architectures", ["x86_64"])
    for arch in arches:
        if arch not in _ARCHES:
            errors.append(f"unsupported architecture "
                          f"{arch!r} (known: {_ARCHES})")
    developer = data.get("developer") or {}
    if developer and not developer.get("name"):
        warnings.append("developer.name is empty")
    # Permissions lint (least privilege gate).
    perm_result = _perms.validate_permissions(
        data.get("permissions", []))
    errors.extend(perm_result["errors"])
    warnings.extend(perm_result["warnings"])
    # File associations sanity.
    for assoc in data.get("file_associations", []) or []:
        mime = (assoc or {}).get("mime", "")
        if "/" not in mime:
            errors.append(f"file association mime {mime!r} "
                          f"is not a valid MIME type")
    return {"errors": errors, "warnings": warnings,
            "valid": not errors}


# ------------------------------------------------------------------ #
# Generation

def _sub(parent, tag, text):
    el = ET.SubElement(parent, tag)
    el.text = str(text)
    return el


def generate_metainfo(data):
    """AppStream metainfo XML from a validated dayo.json."""
    root = ET.Element("component", {"type": "desktop-app"})
    _sub(root, "id", data["app_id"])
    _sub(root, "metadata_license", "CC0-1.0")
    _sub(root, "project_license", data.get("license", ""))
    name = _sub(root, "name", data.get("name", ""))
    name.set("{http://www.w3.org/XML/1998/namespace}lang",
             "en")
    summary = _sub(root, "summary", data.get("summary", ""))
    summary.set("{http://www.w3.org/XML/1998/namespace}lang",
                "en")
    icon = _sub(root, "icon", {"type": "stock"})
    icon.text = Path(data.get("icon", "")).stem or \
        data["app_id"]
    desc = ET.SubElement(root, "description")
    desc.set("{http://www.w3.org/XML/1998/namespace}lang", "en")
    p = ET.SubElement(desc, "p")
    long_text = data.get("description_long") or \
        data.get("description") or data.get("summary", "")
    if isinstance(long_text, list):
        p.text = " ".join(str(x) for x in long_text)
    else:
        p.text = str(long_text)
    cats = ET.SubElement(root, "categories")
    for cat in data.get("categories", ["Utility"]) or \
            ["Utility"]:
        _sub(cats, "category", cat)
    launch = ET.SubElement(root, "launchable",
                           {"type": "desktop-id"})
    launch.text = f"{data['app_id']}.desktop"
    for assoc in data.get("file_associations", []) or []:
        mimetypes = root.find("mimetypes")
        if mimetypes is None:
            mimetypes = ET.SubElement(root, "mimetypes")
        _sub(mimetypes, "mimetype", assoc.get("mime", ""))
    developer = data.get("developer") or {}
    if developer.get("name"):
        dev = ET.SubElement(root, "developer")
        _sub(dev, "name", developer["name"])
    ET.indent(root, space="  ")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            + ET.tostring(root, encoding="unicode") + "\n")


def generate_desktop(data):
    """Freedesktop .desktop entry from a validated dayo.json."""
    app_id = data["app_id"]
    entry = data.get("entry_point", "")
    exec_name = Path(entry).name or app_id
    icon_name = Path(data.get("icon", "")).stem or app_id
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        f"Name={data.get('name', app_id)}",
        f"Comment={data.get('summary', '')}",
        f"Exec={exec_name} %F" if data.get("kind", "gui")
        == "gui" else f"Exec={exec_name}",
        f"Icon={icon_name}",
        f"Terminal={'false' if data.get('kind', 'gui') == 'gui' else 'true'}",
        "Categories=" + ";".join(
            data.get("categories", ["Utility"]) or
            ["Utility"]) + ";",
    ]
    mimes = [a.get("mime") for a in
             (data.get("file_associations") or [])
             if a.get("mime")]
    if mimes:
        lines.append("MimeType=" + ";".join(mimes) + ";")
    lines.append(f"X-Dayo-AppId={app_id}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ #
# Validation of generated artifacts

def validate_metainfo(xml_text):
    errors = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return {"valid": False,
                "errors": [f"metainfo is not well-formed "
                           f"XML: {exc}"]}
    if root.tag != "component":
        errors.append(f"root element is {root.tag!r}, "
                      f"expected 'component'")
    for tag in ("id", "name", "summary", "project_license",
                "description"):
        if root.find(tag) is None:
            errors.append(f"metainfo missing <{tag}>")
    launch = root.find("launchable")
    if launch is None or not (launch.text or "").strip():
        errors.append("metainfo missing launchable desktop "
                      "id")
    return {"valid": not errors, "errors": errors}


def validate_desktop(text):
    errors, warnings = [], []
    required = ("Name", "Exec", "Icon", "Type")
    values = {}
    if not text.startswith("[Desktop Entry]"):
        errors.append("desktop file must start with "
                      "[Desktop Entry]")
    for line in text.splitlines():
        if "=" in line and not line.startswith("["):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    for key in required:
        if not values.get(key):
            errors.append(f"desktop entry missing {key}")
    if values.get("Type") not in (None, "Application"):
        errors.append("Type must be Application")
    if values.get("Exec", "").strip() in ("", "%F"):
        errors.append("Exec has no program")
    return {"valid": not errors, "errors": errors,
            "warnings": warnings, "values": values}


def png_size(path):
    """(width, height) of a PNG via its IHDR, else None."""
    try:
        with open(path, "rb") as fh:
            header = fh.read(24)
    except OSError:
        return None
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def validate_icon(path):
    """Icon must exist and be usable: SVG (any size, needs
    viewBox) or PNG >= 64px. Returns {valid, errors, size}."""
    path = Path(path)
    errors = []
    if not path.is_file():
        return {"valid": False,
                "errors": [f"icon not found: {path}"]}
    if path.suffix.lower() == ".png":
        size = png_size(path)
        if size is None:
            errors.append("icon is not a readable PNG")
        elif min(size) < 64:
            errors.append(f"PNG icon {size[0]}x{size[1]} is "
                          f"below the 64px SDK minimum")
        return {"valid": not errors, "errors": errors,
                "size": size}
    if path.suffix.lower() == ".svg":
        text = path.read_text(errors="ignore")
        if "<svg" not in text:
            errors.append("icon is not an SVG document")
        elif "viewBox" not in text:
            errors.append("SVG icon has no viewBox "
                          "(not scalable as required)")
        return {"valid": not errors, "errors": errors,
                "size": "svg"}
    return {"valid": False,
            "errors": [f"unsupported icon format "
                       f"{path.suffix} (use .svg or .png)"]}


def validate_project(project_dir):
    """Full pre-packaging validation: dayo.json, generated
    metainfo/desktop roundtrip, icon, permissions."""
    data = load_dayofile(project_dir)
    structural = validate_dayofile(data)
    errors = list(structural["errors"])
    warnings = list(structural["warnings"])
    metainfo = generate_metainfo(data)
    meta_check = validate_metainfo(metainfo)
    errors.extend(meta_check["errors"])
    desktop = generate_desktop(data)
    desk_check = validate_desktop(desktop)
    errors.extend(desk_check["errors"])
    icon_rel = data.get("icon", "")
    icon_result = {"valid": True, "errors": []}
    if icon_rel:
        icon_result = validate_icon(
            Path(project_dir) / icon_rel)
        errors.extend(icon_result["errors"])
    else:
        warnings.append("no icon declared in dayo.json")
    entry = Path(project_dir) / data.get("entry_point", "")
    if data.get("entry_point") and not entry.exists():
        errors.append(f"entry point does not exist: "
                      f"{data['entry_point']}")
    return {"valid": not errors, "errors": errors,
            "warnings": warnings, "data": data,
            "metainfo": metainfo, "desktop": desktop,
            "icon": icon_result}
