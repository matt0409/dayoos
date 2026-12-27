# Projects & templates

Studio projects are Dayo SDK projects: a `dayo.json`
manifest (app_id, name, version, developer, license,
entry_point, kind, runtime, dependencies, permissions)
plus `src/`, `resources/`, `tests/`.

## Template sources

| Source | Templates |
|---|---|
| Phase 20 SDK (`dayoos-sdk`) | basic/advanced-python-qt, settings-app, file-manager, media-app, system-utility, developer-tool, notification-app, background-service, ai-app, cpp-qt-basic, rust-basic |
| Dayo Studio visual | visual-qt-app, visual-settings-app, visual-file-utility |

SDK templates are created by `dayo_sdk.templates`
(delegated); visual templates ship with a `design.json`
whose generated `src/ui_*.py` matches the checksum
sidecar, so regeneration is a no-op until you edit.

Create: `dayo-studio new "Name" --template <id>
[--dir DIR] [--app-id ID]`. Recent projects live in
`~/.config/dayoos/studio.json` (no credentials, ever).
