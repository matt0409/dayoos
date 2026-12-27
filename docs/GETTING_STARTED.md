# Getting Started with the Dayo SDK

Five minutes from nothing to an installed Dayo app. Every
command below is real and was run against the SDK test
suite (Phase 20).

## 0. Check your environment

```bash
dayo doctor
```

Reports each tool present/missing with the install hint
(`python3-pyqt6`, `qt6-base-dev`, `flatpak`, …). Missing
tools are guidance, not failure — the SDK never pretends
they ran.

## 1. Create a project

```bash
dayo create "My First App"                 # basic-python-qt
dayo create --list                         # all 12 templates
dayo create "Sys Tool" --template system-utility
```

Creates `./my-first-app/` with `src/`, `dayo.json`,
`resources/icon.svg`, `tests/`, `README.md`, `LICENSE`.

## 2. Validate

```bash
cd my-first-app
dayo validate .
```

Checks dayo.json structure, permission lint (least
privilege; `root`/`sudo` requests are errors), the
generated AppStream metainfo + desktop entry, and the icon
(SVG with viewBox, or PNG ≥ 64px).

## 3. Build and test

```bash
dayo build .      # build.command, else make, else compileall src/
dayo test .       # test.command, else unittest discovery in tests/
```

Exit codes propagate: a failing build/test fails the
command (verified in tests — no simulated success).

## 4. Run it

```bash
dayo run .        # GUI templates need a display + python3-pyqt6
```

## 5. Package and install

```bash
dayo package .                       # real .deb → dist/ + SHA256SUMS
dayo package --format flatpak .      # manifest JSON (build on a flatpak host)
dayo install --yes dist/*.deb        # pkexec-confirmed dpkg install
```

Without `--yes`, install refuses with exit code 3.

## Where things live

| Thing | Path |
|---|---|
| CLI | `/usr/bin/dayo` |
| Library | `dayo_sdk` (python3) |
| Templates | `/usr/share/dayoos/sdk/templates/` |
| Docs payload | `/usr/share/doc/dayoos-sdk/` |
| Workbench | Dayo Developer Workbench (GUI) |
