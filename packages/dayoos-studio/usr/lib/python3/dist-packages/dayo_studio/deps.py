"""Dependency & permission inspection (Phase 28 §7/§12).

Scans project Python imports (AST, no execution) and
compares them with dayo.json `dependencies`; checks
declared Python packages with importlib.util.find_spec
and tools with shutil.which. Permission review delegates
to the SDK whitelist and renders plain-language
descriptions. License inventory comes from the manifest
plus LICENSE files found in the tree. No network access
is performed — "available" means present on this system.
"""

import ast
import importlib.util
import shutil
from pathlib import Path

from . import sdkaccess, workspace

STDLIB_HINT = frozenset({
    "os", "sys", "json", "re", "pathlib", "subprocess",
    "time", "math", "random", "datetime", "collections",
    "itertools", "functools", "threading", "typing",
    "ast", "hashlib", "shutil", "tempfile", "unittest",
})


def scan_imports(project_dir):
    root = workspace.project_root(project_dir)
    imports = {}
    for rel in workspace.python_files(root):
        path = root / rel
        try:
            tree = ast.parse(
                path.read_text(errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.setdefault(
                        alias.name.split(".")[0],
                        set()).add(rel)
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.level == 0:
                    imports.setdefault(
                        node.module.split(".")[0],
                        set()).add(rel)
    # project-local modules (e.g. generated ui_*.py) are
    # neither stdlib nor third-party dependencies
    local = {Path(rel).stem
             for rel in workspace.python_files(root)}
    stdlib = {name for name in imports
              if name in STDLIB_HINT
              or name in local
              or _is_stdlib(name)}
    third = sorted(set(imports) - stdlib)
    return {"imports": {k: sorted(v)
                        for k, v in imports.items()},
            "third_party": third,
            "stdlib_count": len(stdlib)}


def _is_stdlib(name):
    spec = importlib.util.find_spec(name) \
        if name.isidentifier() else None
    if spec is None:
        return False
    origin = spec.origin or ""
    return "site-packages" not in origin \
        and "dist-packages" not in origin \
        and "python3" in origin or origin == "built-in" \
        or spec.submodule_search_locations is not None \
        and "lib-dynload" in origin


def declared_dependencies(project_dir):
    manifest = workspace.load_manifest(project_dir) \
        .get("manifest") or {}
    deps = manifest.get("dependencies") or []
    if isinstance(deps, dict):
        return list(deps.keys())
    return [str(d) for d in deps]


def inspect_dependencies(project_dir):
    root = workspace.project_root(project_dir)
    manifest = workspace.load_manifest(root) \
        .get("manifest") or {}
    declared = declared_dependencies(root)
    scanned = scan_imports(root)
    third = scanned["third_party"]
    # PyQt6/dayo_sdk are platform-provided on Dayo OS.
    platform_provided = {"PyQt6", "dayo_sdk", "dayo_files",
                         "dayo_diag", "dayo_net",
                         "dayo_studio"}
    rows = []
    for name in sorted(set(declared) | set(third)):
        spec = importlib.util.find_spec(name) \
            if name.isidentifier() else None
        rows.append({
            "name": name,
            "declared": name in declared,
            "imported": name in third
            or name in scanned["imports"],
            "present": spec is not None
            or name in platform_provided,
            "platform_provided":
            name in platform_provided,
        })
    tools = {}
    for tool in ("git", "cmake", "meson", "cargo",
                 "flatpak-builder", "appimagetool",
                 "dpkg-deb", "black"):
        tools[tool] = shutil.which(tool) is not None
    runtime = manifest.get("runtime") or {}
    return {
        "dependencies": rows,
        "undeclared_imports": [
            r["name"] for r in rows
            if r["imported"] and not r["declared"]
            and not r["platform_provided"]],
        "missing_declared": [
            r["name"] for r in rows
            if r["declared"] and not r["present"]],
        "tools": tools,
        "runtime": runtime,
    }


def review_permissions(project_dir):
    manifest = workspace.load_manifest(project_dir) \
        .get("manifest") or {}
    permissions = manifest.get("permissions") or []
    try:
        result = sdkaccess.validate_permissions(
            permissions)
        described = []
        for perm in permissions:
            try:
                info = sdkaccess.sdk_module(
                    "permissions").describe(perm)
                if isinstance(info, dict):
                    text = info.get("description") or perm
                else:
                    text = str(info)
            except Exception:  # noqa: BLE001
                text = perm
            described.append({"permission": perm,
                              "description": text})
        return {"valid": result.get("valid", True),
                "errors": result.get("errors") or [],
                "warnings":
                result.get("warnings") or [],
                "permissions": described,
                "source": "dayo-sdk"}
    except sdkaccess.SdkUnavailable as exc:
        return {"valid": False,
                "errors": [str(exc)],
                "warnings": [],
                "permissions": [
                    {"permission": p, "description": p}
                    for p in permissions],
                "source": "unavailable"}


def license_inventory(project_dir):
    root = workspace.project_root(project_dir)
    manifest = workspace.load_manifest(root) \
        .get("manifest") or {}
    files = []
    for candidate in ("LICENSE", "LICENSE.md",
                      "LICENSE.txt", "COPYING"):
        path = root / candidate
        if path.is_file():
            files.append(candidate)
    return {"declared": manifest.get("license"),
            "license_files": files,
            "note": "declared license comes from "
                    "dayo.json; files found in the "
                    "project root are listed, their "
                    "full text is yours to review"}
