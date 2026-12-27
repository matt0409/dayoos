"""Dayo SDK doctor (Phase 20): environment diagnostics.

Reports present/absent honestly for every tool the SDK
uses or templates expect. Absence is guidance, never a
faked success: each check carries the install hint used
in the docs.
"""

import shutil
import sys
from pathlib import Path

from . import config as _cfg

_CHECKS = [
    ("python3", "Python 3 interpreter (SDK + templates)",
     "apt install python3"),
    ("python3-pyqt6", "PyQt6 (GUI apps + Workbench)",
     "apt install python3-pyqt6"),
    ("gcc", "C compiler (C++ templates)",
     "apt install build-essential"),
    ("g++", "C++ compiler", "apt install g++"),
    ("make", "make", "apt install make"),
    ("cmake", "CMake (C++ Qt6 template)",
     "apt install cmake qt6-base-dev"),
    ("qmake6", "qmake6 (Qt6)", "apt install qt6-base-dev"),
    ("cargo", "Rust/Cargo (experimental template)",
     "install via rustup (not in base image)"),
    ("dpkg-deb", "DEB packaging (dpkg-deb)",
     "apt install dpkg-dev"),
    ("flatpak", "Flatpak (sandboxed packaging)",
     "apt install flatpak"),
    ("flatpak-builder", "Flatpak Builder",
     "apt install flatpak-builder"),
    ("bwrap", "bubblewrap (sandbox runtime)",
     "apt install bubblewrap"),
    ("gdb", "GDB debugger", "apt install gdb"),
    ("notify-send", "Desktop notifications",
     "apt install libnotify-bin"),
    ("pkg-config", "pkg-config (C/C++ builds)",
     "apt install pkg-config"),
]


def _pyqt6_present():
    try:
        import PyQt6.QtCore  # noqa: F401, PLC0415
        return True
    except Exception:  # noqa: BLE001
        return False


def check_tools():
    results = []
    for tool, purpose, hint in _CHECKS:
        if tool == "python3-pyqt6":
            found = _pyqt6_present()
            path = "python import" if found else None
        elif tool == "python3":
            found = True
            path = sys.executable
        else:
            path = shutil.which(tool)
            found = path is not None
        results.append({
            "tool": tool, "purpose": purpose,
            "present": found, "path": path,
            "hint": "" if found else hint,
        })
    return results


def check_sdk_payload():
    templates = _cfg.templates_dir()
    docs = _cfg.docs_dir()
    return {
        "templates_dir": str(templates),
        "templates_present": templates.is_dir(),
        "template_count": (len([p for p in templates.iterdir()
                                if p.is_dir()])
                           if templates.is_dir() else 0),
        "docs_dir": str(docs),
        "docs_present": docs.is_dir(),
    }


def run_doctor():
    tools = check_tools()
    present = sum(1 for t in tools if t["present"])
    payload = check_sdk_payload()
    missing_core = [t["tool"] for t in tools
                    if not t["present"] and t["tool"] in (
                        "python3", "dpkg-deb")]
    return {
        "tools": tools,
        "present_count": present,
        "total_count": len(tools),
        "missing_core": missing_core,
        "payload": payload,
        "detail": (f"{present}/{len(tools)} tools present; "
                   f"templates: "
                   f"{'found' if payload['templates_present'] else 'NOT FOUND'}"
                   " — absent tools are guidance only, the "
                   "SDK never pretends they ran"),
    }
