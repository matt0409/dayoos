"""Packaging & validation (Phase 28 §8).

Delegates real work to Phase 20 `dayo_sdk.packaging`:
.deb via dpkg-deb (genuinely buildable here), Flatpak
manifest generation, AppImage metadata staging.
Validation layers SDK manifest/permissions checks with
Studio-native checks (icon presence, desktop entry
generation, license inventory). Nothing is "published"
or signed here; install-test is a separate confirmed
step. SBOM output is a simple SPDX-2.3 JSON listing the
project's declared dependencies.
"""

import json
import re
import time
from pathlib import Path

from . import audit, sdkaccess, workspace

KNOWN_LICENSES = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause",
    "GPL-2.0-only", "GPL-3.0-only", "LGPL-2.1-only",
    "LGPL-3.0-only", "ISC", "MPL-2.0", "CC0-1.0",
    "Unlicense", "proprietary",
})


class PackagingError(Exception):
    pass


def validate_package(project_dir):
    root = workspace.project_root(project_dir)
    steps = []
    # SDK manifest validation (the authoritative gate)
    try:
        sdk_result = sdkaccess.validate_project(root)
        steps.append({
            "step": "sdk-manifest",
            "valid": bool(sdk_result.get("valid")),
            "errors": sdk_result.get("errors") or [],
            "warnings": sdk_result.get("warnings") or [],
            "source": "dayo-sdk",
        })
        data = sdk_result.get("data") or {}
    except sdkaccess.SdkUnavailable as exc:
        steps.append({
            "step": "sdk-manifest", "valid": False,
            "errors": [str(exc)], "warnings": [],
            "source": "dayo-sdk"})
        data = {}
        try:
            data = workspace.load_manifest(root) \
                .get("manifest") or {}
        except workspace.WorkspaceError:
            data = {}
    # Icon presence
    icon_rel = data.get("icon", "")
    icon_ok = bool(icon_rel
                   and (root / icon_rel).is_file())
    steps.append({
        "step": "icon", "valid": icon_ok,
        "errors": [] if icon_ok else
        [f"icon missing or not found: {icon_rel!r}"],
        "warnings": [], "source": "studio"})
    # License recognized?
    license_id = data.get("license", "")
    license_ok = license_id in KNOWN_LICENSES
    steps.append({
        "step": "license", "valid": license_ok,
        "errors": [],
        "warnings": [] if license_ok else
        [f"license {license_id!r} not in the known "
         f"SPDX list — catalogs may reject it"],
        "source": "studio"})
    # Entry point exists
    entry_rel = data.get("entry_point", "")
    entry_ok = bool(entry_rel
                    and (root / entry_rel).is_file())
    steps.append({
        "step": "entry-point", "valid": entry_ok,
        "errors": [] if entry_ok else
        [f"entry point missing: {entry_rel!r}"],
        "warnings": [], "source": "studio"})
    # Desktop entry generation sanity
    try:
        desktop = sdkaccess.generate_desktop(data)
        desktop_ok = "Exec=" in desktop \
            and "/usr/bin/" not in desktop.split(
                "Exec=")[1].splitlines()[0]
        steps.append({
            "step": "desktop-entry",
            "valid": bool(desktop_ok),
            "errors": [] if desktop_ok else
            ["generated desktop Exec must be a bare "
             "command name"],
            "warnings": [], "source": "dayo-sdk"})
    except Exception as exc:  # noqa: BLE001
        steps.append({
            "step": "desktop-entry", "valid": False,
            "errors": [str(exc)], "warnings": [],
            "source": "dayo-sdk"})
    errors = [e for s in steps for e in s["errors"]]
    warnings = [w for s in steps for w in s["warnings"]]
    audit.record("package.validate", str(root),
                 valid=not errors)
    return {"valid": not errors, "errors": errors,
            "warnings": warnings, "steps": steps,
            "app_id": data.get("app_id"),
            "name": data.get("name"),
            "version": data.get("version")}


def build_deb(project_dir, out_dir=None):
    # Validate first (SDK build_deb also validates;
    # our step gives the structured report either way).
    report = validate_package(project_dir)
    if not report["valid"]:
        raise PackagingError(
            "validation failed: "
            + "; ".join(report["errors"][:5]))
    try:
        result = sdkaccess.build_deb(
            project_dir, out_dir=out_dir)
    except sdkaccess.SdkUnavailable as exc:
        raise PackagingError(str(exc)) from exc
    audit.record("package.deb", str(project_dir),
                 result=str(result)[:120])
    return {"built": True, "via": "dayo-sdk/dpkg-deb",
            "result": result,
            "validation": report}


def build_flatpak_manifest(project_dir, out_path=None):
    try:
        result = sdkaccess.build_flatpak_manifest(
            project_dir, out_path=out_path)
    except sdkaccess.SdkUnavailable as exc:
        raise PackagingError(str(exc)) from exc
    audit.record("package.flatpak-manifest",
                 str(project_dir))
    return {"built": "manifest-only",
            "detail": "Flatpak manifest generated; "
                      "building the .flatpak needs "
                      "flatpak-builder (not present "
                      "in this environment) — Dayo "
                      "does not claim a built bundle",
            "via": "dayo-sdk", "result": result}


def stage_appimage(project_dir, out_dir=None):
    try:
        result = sdkaccess.stage_appimage(
            project_dir, out_dir=out_dir)
    except sdkaccess.SdkUnavailable as exc:
        raise PackagingError(str(exc)) from exc
    audit.record("package.appimage-stage",
                 str(project_dir))
    return {"built": "staging-only",
            "detail": "AppDir staging prepared; the "
                      "final .AppImage needs "
                      "appimagetool (not present "
                      "here) — not claimed as built",
            "via": "dayo-sdk", "result": result}


def build_sbom(project_dir, out_path=None):
    """SPDX-2.3 JSON from declared dependencies."""
    root = workspace.project_root(project_dir)
    manifest = workspace.load_manifest(root) \
        .get("manifest") or {}
    packages = []
    deps = manifest.get("dependencies") or []
    if isinstance(deps, dict):
        dep_items = list(deps.items())
    else:
        dep_items = [(d, "") for d in deps]
    for name, spec in dep_items:
        packages.append({
            "SPDXID": "SPDXRef-Package-"
                      + re.sub(r"[^A-Za-z0-9.-]", "-",
                               str(name)),
            "name": str(name),
            "versionInfo": str(spec or "NOASSERTION"),
            "supplier": "NOASSERTION",
            "downloadLocation": "NOASSERTION",
        })
    runtime = manifest.get("runtime") or {}
    for name, spec in runtime.items():
        packages.append({
            "SPDXID": "SPDXRef-Runtime-"
                      + re.sub(r"[^A-Za-z0-9.-]", "-",
                               str(name)),
            "name": f"runtime:{name}",
            "versionInfo": str(spec),
            "supplier": "NOASSERTION",
            "downloadLocation": "NOASSERTION",
        })
    doc = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{manifest.get('app_id', 'project')}-sbom",
        "creationInfo": {
            "created": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "creators": ["Tool: dayo-studio"],
        },
        "packages": packages,
    }
    text = json.dumps(doc, indent=2)
    if out_path:
        target = Path(out_path)
        target.parent.mkdir(parents=True,
                            exist_ok=True)
        target.write_text(text)
    audit.record("package.sbom", str(root),
                 packages=len(packages))
    return {"sbom": doc, "written": str(out_path)
            if out_path else None,
            "package_count": len(packages)}
