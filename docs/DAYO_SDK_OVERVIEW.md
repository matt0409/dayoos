# Dayo SDK Overview

The **Dayo SDK** (1.0.0) is the official developer platform
for Dayo OS: libraries, templates, the `dayo` CLI, packaging
(built on AppStream + DEB/Flatpak), a permission model, and
the Developer Workbench. It targets the actual Dayo stack:

- **Base:** Debian 13 (trixie), KDE Plasma, Qt 6.
- **Framework:** Qt 6 — PyQt6 is the reference binding (all
  13 shipped Dayo apps use it); C++17/Qt6 via CMake template.
- **Languages:** Python 3.11+ (stable), C++ Qt6
  (experimental template), Rust (experimental scaffold,
  toolchain not in base image), JavaScript/TypeScript
  (**not supported** for native apps — evaluated: only
  webview stacks exist there, which Dayo rejects).

## Architecture

```
dayo.json ──► dayo_sdk.manifest ──► AppStream metainfo + .desktop
     │              │
     │              └─► validation (structure, icon, permissions)
     ├─► dayo_sdk.permissions ──► Flatpak finish-args (linted)
     ├─► dayo_sdk.packaging ──► .deb (dpkg-deb) / Flatpak manifest /
     │                          AppImage metadata + SHA256SUMS
     └─► dayo_sdk.project ──► real build/test/run subprocesses
dayo_sdk.systeminfo / .notify / .settings / .files  (runtime APIs)
dayo_sdk.doctor           (honest environment diagnostics)
dayo_sdk.templates        (12 official starters, `dayo create`)
```

## SDK versioning & compatibility (§15)

- SDK version tracks the Dayo release it ships with
  (SDK 1.0.0 ↔ Dayo 1.0.0 "Aurora", channel `development`).
- **API stability:** modules are marked `stable` or
  `experimental` in `dayo_sdk.engine.API_STABILITY`.
  Stable APIs keep their contract across SDK minors;
  experimental ones may change, always with a migration
  note in this file's changelog section below.
- **Minimum requirements:** apps declare
  `min_dayos_version` in dayo.json; older systems refuse
  via the manifest, not silently.
- **Deprecation:** an API is deprecated for at least one
  major version before removal; removal is a major-version
  event with migration guidance here.

### Changelog

- **1.0.0** (2026-12-27): initial SDK. `dayo` CLI,
  `dayo_sdk` library, 12 templates, Workbench, DEB
  packaging, Flatpak manifest generation, permission model.
  No deprecated APIs yet.

## What is deliberately NOT in the SDK

- No general-purpose IDE (the Workbench drives the CLI;
  edit in your editor — VS Code/VSCodium/Neovim all work).
- No publishing service: packages are built and validated
  locally; catalog listing is a reviewed, manual process
  (see DEVELOPER_FAQ.md). Nothing is auto-published.
- No signing keys: the SDK generates SHA256SUMS integrity
  sidecars and refuses to invent signatures (Phase 16
  release discipline applies to apps too).
