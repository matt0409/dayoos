"""Dayo SDK engine façade (Phase 20).

One entry point for the CLI and the Developer Workbench.
Everything here delegates to the focused modules; nothing
in the SDK simulates a build, a package, or a permission
grant.
"""

from . import (SDK_NAME, SDK_VERSION, config as _cfg,  # noqa: F401
               doctor, manifest, packaging, permissions,
               project, settings, systeminfo, templates)

# API stability levels (docs/DAYO_SDK_OVERVIEW.md §15):
#   stable       — contract kept across SDK minors
#   experimental — may change with a migration note
API_STABILITY = {
    "systeminfo": "stable",
    "notify": "stable",
    "settings": "stable (read-only)",
    "files": "stable",
    "permissions": "stable",
    "manifest": "stable",
    "packaging": "stable (DEB), experimental (Flatpak/AppImage)",
    "templates": "stable",
    "project": "stable",
    "doctor": "stable",
}

LANGUAGES = {
    "python": {"supported": True, "stability": "stable",
               "note": "Python 3.11+ with PyQt6 for GUI apps; "
                       "the SDK library itself is stdlib-only"},
    "cpp": {"supported": True, "stability": "experimental",
            "note": "C++17 + Qt 6 via CMake template; needs "
                    "qt6-base-dev (doctor detects)"},
    "rust": {"supported": False, "stability": "experimental",
             "note": "Scaffold template only; rustc/cargo "
                     "are not in the base image"},
    "javascript": {"supported": False,
                   "stability": "not-supported",
                   "note": "Evaluated and rejected for native "
                           "apps: only webview stacks "
                           "(Tauri/Electron) exist there; "
                           "Dayo native = Qt"},
}


def sdk_info():
    payload = _cfg.templates_dir()
    return {
        "name": SDK_NAME,
        "version": SDK_VERSION,
        "min_dayos_version": "1.0.0",
        "framework": "Qt 6 (PyQt6 reference binding)",
        "languages": LANGUAGES,
        "api_stability": API_STABILITY,
        "templates": [t["id"] for t in templates.list_templates()],
        "templates_dir": str(payload),
        "templates_present": payload.is_dir(),
        "doctor": doctor.run_doctor()["detail"],
        "detail": "Dayo SDK 1.0.0 — Qt framework, AppStream "
                  "manifests, DEB packaging, Flatpak manifest "
                  "generation.",
    }


def validate(project_dir):
    return manifest.validate_project(project_dir)


def create(name, template_id="basic-python-qt", **kwargs):
    return templates.create_project(name, template_id,
                                    **kwargs)
