# Dayo Developer Platform (in-package pointer)

This package installs the **Dayo SDK**: the `dayo` CLI, the
`dayo_sdk` Python library, 12 official templates under
`/usr/share/dayoos/sdk/templates/`, and the Developer
Workbench.

Full documentation lives in the Dayo OS repository under
`docs/`:

- `DAYO_SDK_OVERVIEW.md` — architecture, languages, versioning
- `GETTING_STARTED.md` — first app in five commands
- `NATIVE_APP_DEVELOPMENT.md` — the Qt framework, lifecycle
- `DAYO_SYSTEM_API.md` — System Info / Notification / Settings /
  File / Application APIs (real, documented, honest limits)
- `APP_MANIFEST_SPECIFICATION.md` — dayo.json + AppStream
- `APPLICATION_PERMISSIONS.md` — declarations, linting, sandboxing
- `APPLICATION_PACKAGING.md` — DEB (real builds), Flatpak
  manifests, AppImage metadata
- `DAYO_CLI_REFERENCE.md` — every `dayo` command + exit codes
- `APPLICATION_TEMPLATES.md` — the 12 templates
- `TESTING_AND_DEBUGGING.md` — build/test/debug workflow
- `ACCESSIBILITY_GUIDELINES.md`, `LOCALIZATION_GUIDE.md`,
  `DEVELOPER_FAQ.md`

Quick start:

```bash
dayo doctor                                  # what is installed?
dayo create "My First App"                   # basic-python-qt
cd my-first-app
dayo validate . && dayo build . && dayo test .
dayo package .                               # real .deb in dist/
dayo install --yes dist/*.deb                # pkexec-confirmed
```
