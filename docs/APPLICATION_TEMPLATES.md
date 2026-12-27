# Dayo Application Templates

`dayo create <name> --template <id>` (or the Workbench
Templates tab) generates a ready project: source, dayo.json,
icon, README, LICENSE, and a smoke test. Substitution
(`{{APP_NAME}}`, `{{APP_ID}}`, `{{SLUG}}`) applies to file
contents *and* filenames.

| Template | Kind | Language | Stability | Highlights |
|---|---|---|---|---|
| `basic-python-qt` | gui | Python/PyQt6 | stable | Single-window starter; headless-importable |
| `advanced-python-qt` | gui | Python/PyQt6 | stable | Tabs, QSettings notes page, status bar |
| `system-utility` | cli | Python | stable | System Information API + /proc fallback |
| `settings-app` | gui | Python/PyQt6 | stable | Preferences form via QSettings |
| `media-app` | gui | Python/PyQt6 | stable | mpv/vlc detection; honest disabled state |
| `file-manager` | gui | Python/PyQt6 | stable | Native dialogs, read-only listing |
| `notification-app` | gui | Python/PyQt6 | stable | Real notifications via `dayo_sdk.notify` |
| `ai-app` | gui | Python/PyQt6 | experimental | Dayo AI chat gated on a live provider |
| `developer-tool` | gui | Python/PyQt6 | stable | Runs `dayo doctor`, renders results |
| `background-service` | service | Python | stable | systemd user unit + worker loop |
| `cpp-qt-basic` | gui | C++/Qt6 | experimental | CMake hello-window (needs qt6-base-dev) |
| `rust-basic` | gui | Rust | experimental | Cargo scaffold (toolchain not in base) |

Every template passes `dayo validate` and its smoke test
immediately after generation (asserted for all 12 in the
Phase 20 test suite). GUI templates need PyQt6 + a display
to *run*; they import and validate headlessly.

Choosing: start with `basic-python-qt` unless you know you
need a CLI/service/C++. The AI template never simulates
answers — it enables its chat box only when Phase 17
reports a real provider.
