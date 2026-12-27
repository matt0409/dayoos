"""Dayo File API helpers (Phase 20).

Real file dialogs require a GUI toolkit: when PyQt6 and a
display are available, `open_dialog`/`save_dialog` use
QFileDialog; otherwise they return a structured unavailable
result (never a fake path). The pure helpers below enforce
the SDK's path-safety rules for sandboxed apps: declared
filesystem scopes are checked before access.
"""

import os
from pathlib import Path


def qt_available():
    try:
        import PyQt6.QtWidgets  # noqa: F401, PLC0415
        return True
    except Exception:  # noqa: BLE001
        return False


def _dialog(kind):
    if not qt_available():
        return None, ("PyQt6/display unavailable — file "
                      "dialogs need the GUI toolkit; call "
                      "this from a Qt application")
    try:
        from PyQt6.QtWidgets import QApplication, QFileDialog
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)
    app = QApplication.instance() or QApplication([])
    if kind == "open":
        path, _ = QFileDialog.getOpenFileName(app.activeWindow())
    elif kind == "save":
        path, _ = QFileDialog.getSaveFileName(app.activeWindow())
    else:  # directory
        path = QFileDialog.getExistingDirectory(
            app.activeWindow())
    return path or None, ""


def open_dialog():
    """Ask the user for a file to open (GUI required)."""
    path, detail = _dialog("open")
    return {"path": path, "detail": detail}


def save_dialog():
    path, detail = _dialog("save")
    return {"path": path, "detail": detail}


def directory_dialog():
    path, detail = _dialog("directory")
    return {"path": path, "detail": detail}


def is_within(path, roots):
    """True when path resolves inside one of roots."""
    target = Path(path).resolve()
    for root in roots or []:
        base = Path(root).expanduser().resolve()
        if target == base or base in target.parents:
            return True
    return False


def allowed_roots(permissions):
    """Home/XDG roots implied by declared permissions.

    Mirrors permissions.py scopes; unknown scopes grant
    nothing (least privilege)."""
    home = Path.home()
    table = {
        "filesystem:home": [home],
        "filesystem:home:ro": [home],
        "filesystem:xdg-documents": [
            home / "Documents"],
        "filesystem:xdg-download": [
            home / "Downloads"],
        "filesystem:xdg-pictures": [home / "Pictures"],
        "filesystem:xdg-music": [home / "Music"],
        "filesystem:xdg-videos": [home / "Videos"],
    }
    roots = []
    for perm in permissions or []:
        roots.extend(table.get(perm, []))
    return roots


def check_access(path, permissions):
    """Would `path` be inside the app's declared scopes?"""
    roots = allowed_roots(permissions)
    allowed = is_within(path, roots)
    return {"allowed": allowed, "path": str(path),
            "roots_checked": [str(r) for r in roots],
            "detail": ("inside declared scope" if allowed
                       else "outside every declared "
                            "filesystem scope (least "
                            "privilege: access denied by "
                            "the SDK model)")}
