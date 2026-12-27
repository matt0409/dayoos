# Dayo Development Studio

Dayo Development Studio is the native development
environment for Dayo OS applications, building on the
Phase 20 SDK (`dayoos-sdk`) instead of duplicating it.

## What it does

- **Projects** — create from 12 SDK templates plus 3
  Studio visual templates; recent projects; dayo.json
  validation.
- **Visual designer** — a real drag-and-edit canvas over
  `design.json`; generates editable PyQt6 source with
  manual-edit protection (checksum sidecar + USER block).
- **Editor** — confined text editing inside the project,
  syntax diagnostics, AST outline, project search, honest
  formatting (black when installed).
- **Build/run** — delegated to the SDK ladder
  (build.command → Makefile → compileall), unittest
  discovery, supervised unprivileged runs with stop/logs.
- **Packaging** — real `.deb` via dpkg-deb; Flatpak
  manifests and AppImage staging (validated, honestly
  reported as such).
- **Git** — safe structured operations; no force-push, no
  token handling, no push at all in Studio.
- **AI assistance** — local AST explanations; LLM via
  Phase 17 only with explicit consent.
- **Extensions** — manifest-declared packages installed
  after permission review; Studio v1 executes no
  extension code.

## Quick start

```sh
dayo-studio templates
dayo-studio new "My App" --template visual-qt-app
dayo-studio validate ~/my-app
dayo-studio build ~/my-app
dayo-studio test ~/my-app
dayo-studio package deb ~/my-app --out dist/
```

See `docs/` in this package for each subsystem.
