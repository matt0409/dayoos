# Cloud Architecture

`dayoos-cloud` is deliberately separate from the core OS.
If the package is removed, the OS loses nothing else.

## Module map (`dayo_cloud/`)

| Module           | Responsibility |
|------------------|----------------|
| `config`         | XDG config (`~/.config/dayoos/cloud.json`), defaults all-off, atomic 0600 saves, privacy-toggle mapping |
| `credentials`    | Secret Service token store; memory-only fallback; no plaintext files |
| `audit`          | Append-only `cloud-audit.jsonl`; actions only, never secrets |
| `account`        | OIDC client: discovery, PKCE, exchange, userinfo, revocation |
| `devices`        | Persistent local device identity + paired-device registry |
| `providers`      | `LocalFolderProvider`, `WebDAVProvider`; documented unimplemented contracts for S3/Google/OneDrive |
| `sync_engine`    | Three-way content-hash planner, conflict preservation, offline queue, history |
| `settings_sync`  | Versioned settings bundle export/preview/apply with local backup |
| `backup_link`    | Phase 6 verification-gated backup upload; encryption honesty |
| `sharing`        | UDP discovery + TCP paired transfers, hash verification, sanitisation |
| `clipboard`      | Sensitive-content classifier + toggle gate |
| `remote`         | Remote-access policy, health-request gate, audit |
| `engine`         | Façade: overview, payload handler, Phase 17 read-only explain |

## Data flow & invariants

- Sync state (`sync-state.json`), the offline queue
  (`sync-queue.json`), history (`sync-history.jsonl`), and
  the audit log live under the XDG data home, 0700.
- Providers expose `list_files/read/write/delete/stat`
  over relative paths; traversal (`..`) is refused.
- The engine never deletes local files, never applies
  remote settings without confirmation, and refuses to run
  while disabled or paused.
- Failure to reach a provider degrades to "queued" +
  honest status; the desktop is never blocked.
- Security Center integration: token backend status,
  audit log, and per-feature toggles are surfaced in the
  Cloud Manager Privacy tab and via `dayo-cloud status`.

## API contracts

Providers and the sharing protocol are contracts between
Dayo components (and potentially other clients):

- Provider paths are relative, `/`-separated, no `..`.
- Sharing frames are newline-JSON headers + raw bytes;
  every offer carries a pairing code compared with
  `secrets.compare_digest`; file hashes are SHA-256.
- Settings bundles are versioned JSON at
  `.dayo/settings-bundle.json` on the provider.

See `PROVIDER_INTEGRATION.md` and `DEVICE_FILE_SHARING.md`.
