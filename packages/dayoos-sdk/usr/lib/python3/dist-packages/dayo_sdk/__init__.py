"""Dayo SDK (Phase 20) — official development platform for Dayo OS.

Public API surface (stable in SDK 1.0, see
docs/DAYO_SDK_OVERVIEW.md for stability levels):

- config      — SDK paths & template resolution
- systeminfo  — System Information API (real /proc, os-release)
- notify      — Notification API (desktop notifications)
- settings    — Settings API (read-only KDE theme/settings)
- files       — File API helpers (dialogs need a GUI toolkit)
- permissions — permission declaration model + validation
- manifest    — AppStream metainfo + .desktop generation/validation
- packaging   — DEB / Flatpak-manifest / AppImage-metadata builds
- templates   — official starter templates + project generator
- doctor      — environment diagnostics (honest present/absent)
- project     — build/test/run/clean orchestration (real subprocess)
- engine      — façade: sdk_info(), create/validate/package helpers
"""

SDK_VERSION = "1.0.0"
SDK_NAME = "Dayo SDK"
DAYO_MIN_VERSION = "1.0.0"

__all__ = [
    "SDK_VERSION", "SDK_NAME", "DAYO_MIN_VERSION",
]
