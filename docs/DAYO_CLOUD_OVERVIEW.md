# Dayo Cloud Overview

Phase 21 adds an **optional** cloud ecosystem to Dayo OS:
Dayo ID sign-in (client only), device registration, file
and settings synchronization, cloud backup integration,
LAN device-to-device sharing, clipboard/notification side
channels, and a policy-first remote-access layer.

**Dayo operates no cloud backend.** There is no Dayo
account server, no Dayo storage, and no Dayo relay. What
ships in `dayoos-cloud` is client software that talks to
services *you* configure: your own OIDC issuer, your own
WebDAV server (Nextcloud works over ordinary WebDAV), or
a folder you already mount yourself.

## Defaults

Everything is off and unconfigured on a fresh install:

| Feature            | Default state        |
|--------------------|----------------------|
| Dayo ID (OIDC)     | not configured       |
| File sync          | disabled             |
| Settings sync      | disabled             |
| Cloud backup       | disabled             |
| LAN sharing        | disabled (binds nothing until started at your request) |
| Clipboard sync     | disabled             |
| Remote access      | disabled, no listener |

The OS, apps, Backup Manager, and Security Center work
completely offline with none of this configured.

## Components

- `dayoos-cloud` package: `dayo_cloud` engine library,
  `dayo-cloud` CLI, Dayo Cloud Manager GUI.
- Providers: `LocalFolderProvider` (a folder you choose)
  and `WebDAVProvider` (any WebDAV server, incl.
  Nextcloud). S3 / Google Drive / OneDrive providers are
  documented contracts, **not implemented** — see
  `PROVIDER_INTEGRATION.md`.
- Reuses Phase 6 (Backup Manager verification, destinations),
  Phase 17 (read-only AI explanations), Phase 19 (health
  summaries, notifications), Phase 20 (permission vocabulary).

## Hard guarantees

- No silent uploads: sync runs only when you enable it and
  press Run (or the CLI `sync run`); the engine never
  launches itself.
- No silent overwrites: conflicts preserve both sides;
  remote settings apply only after preview + confirmation
  with a local backup taken first.
- Local files are never deleted by sync. Remote deletions
  propagate only when the remote copy is unchanged since
  the last sync.
- Tokens live in the Secret Service (keyring) or memory
  only — never in plaintext files, logs, or the repo.
- Remote access opens no listener and grants no shell;
  health-report requests from paired devices are opt-in,
  read-only, and audit-logged.
- The cloud layer can be fully disabled at any time
  (Privacy tab toggles); Dayo ID is never required to
  install or use Dayo OS.

See `CLOUD_ARCHITECTURE.md` for the module map and
`CLOUD_PRIVACY.md` for exactly what can leave the machine.
