# Dayo SDK surface for apps

Applications built in Studio use the Phase 20 SDK
(`dayoos-sdk`, `dayo_sdk` Python package and the `dayo`
CLI). Key modules:

| Module | Purpose |
|---|---|
| `dayo_sdk.config` | platform config paths |
| `dayo_sdk.manifest` | dayo.json load/validate, desktop + metainfo generation |
| `dayo_sdk.permissions` | permission whitelist, descriptions, flatpak finish-args |
| `dayo_sdk.notify` | desktop notifications |
| `dayo_sdk.settings` | application settings storage |
| `dayo_sdk.files` | user file helpers (home-scoped) |
| `dayo_sdk.systeminfo` | device/OS information (read-only) |
| `dayo_sdk.project` | build/test/run/clean ladder |
| `dayo_sdk.packaging` | .deb / Flatpak manifest / AppImage staging |
| `dayo_sdk.doctor` | toolchain & runtime checks |

Privileged operations are never granted to apps:
install/remove and system changes go through Polkit via
the SDK/App Center, and third-party apps run
unprivileged. Declare every permission in dayo.json;
Studio's Permissions tab renders the plain-language
review from the SDK whitelist.
