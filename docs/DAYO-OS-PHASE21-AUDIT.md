# Phase 21 Audit — Cloud Ecosystem & Device Synchronization

Date: 2026-12-27 · Base: Phase 20 (merged to `main` as PR #13,
merge commit f006fef) · Branch: `arena/3488905e-dayoos`
(session-pinned; new PR for Phase 21).

## 1. What exists today (verified by grep/probe)

- **No cloud, sync, account, WebDAV, rclone, Nextcloud, OIDC,
  LocalSend/KDE Connect or WireGuard code exists anywhere in
  the repo** (only an unrelated docs mention in
  GAME-STREAMING.md). Greenfield — built new, reusing engines.
- **Hosts tools:** present: curl, wget, ssh (client), openssl.
  Absent: rclone, restic, borg, sshd, wg, gpg, kdeconnect-cli,
  localsend, flatpak/bwrap (as before).
- **Credentials:** Phase 17 `CredentialStore` — Secret Service
  (keyring) preferred; file fallback is plaintext JSON at
  0600. **Decision:** Dayo ID refresh/access tokens use the
  keyring backend only; without a Secret Service they live
  in process memory for the session (never plaintext on disk).
- **Backup (Phase 6):** destinations are filesystem paths;
  `verify_backup`/`list_backups`/`destination_info` reusable.
  Cloud backup design: point a destination at a mounted
  cloud folder, or upload via the SDK's WebDAV provider.
  Encryption honesty: restic/borg absent → Dayo reports
  destination encryption as *not configured by Dayo*.
- **Security (Phase 14):** separate per-feature toggles +
  audit log live in the cloud config; Security Center itself
  is untouched. **AI (Phase 17):** read-only explain hook
  (same pattern as Phase 19), never a data path.
  **Maintenance (Phase 19):** cloud failures surface via
  notifications/health patterns, not new daemons.
  **SDK (Phase 20):** permission vocabulary reused
  (network/notifications/filesystem scopes).

## 2. Architecture decisions

1. **Providers (modular):** `LocalFolderProvider` (real —
   a user-chosen directory, e.g. a mounted Nextcloud/rclone
   DAV folder) and `WebDAVProvider` (`http.client`:
   PROPFIND/GET/PUT/DELETE/MKCOL — real, testable against a
   local stub server). Nextcloud = documented WebDAV URL
   convention on the same provider. S3/Google Drive/OneDrive:
   **NOT IMPLEMENTED** (interface + requirements documented;
   no claim without auth+transfer+error testing).
2. **Sync engine:** content-hash manifest state; three-way
   plan (upload / download / conflict / delete); conflicts
   preserve both sides (conflict copy, never silent
   overwrite, never older-over-newer); deletes propagate
   only when the other side is unchanged since last sync;
   persisted offline queue; pause/resume; full audit log.
3. **Dayo ID = OIDC client, no invented backend:** discovery
   document fetch, Authorization Code + PKCE (S256) URL
   builder, code exchange, userinfo, revocation sign-out —
   all against a **user-configured issuer** (none by
   default → honest "not configured"). Device registration
   is a local registry + payload builder until a backend
   is deployed by the user/org.
4. **Device sharing:** UDP-broadcast discovery + TCP
   transfer with a 6-digit pairing code shown on the
   receiver, explicit accept, SHA-256 verification,
   basename-only path sanitisation, size limits, never
   auto-execute. Clipboard/device notifications ride the
   same paired channel behind per-feature toggles, with a
   sensitive-content classifier that refuses password/
   token-like clipboard text.
5. **Remote access:** policy-first. Off by default; enabling
   is an explicit confirmed action recorded in the audit
   log; status reports ssh/sshd/wireguard presence honestly
   (all absent here). No listener is opened by Dayo code,
   no hidden access, no remote root.
6. **Offline-first:** every feature degrades to local-only;
   sync queue persists across restarts; network loss never
   crashes anything (all provider errors are values, not
   exceptions escaping).
7. **Defaults:** everything OFF/unconfigured. ISO ships the
   code only — no endpoints, no credentials, no user data.

## 3. Classification preview

IMPLEMENTED (testable here): provider abstraction ×2, sync
engine + conflicts, settings sync preview/apply, LAN sharing
(+pairing/clipboard policy), OIDC client machinery vs stub
issuer, device registry, audit log, Cloud Manager GUI
(compiled), CLI. PARTIALLY: cloud backup (Phase 6 + WebDAV
upload path; encrypted-cloud needs restic on host).
NOT TESTED: real Nextcloud/WebDAV server interop, WireGuard
sessions, cross-device LAN on a real network. NOT IMPLEMENTED:
account backend, S3/Google/OneDrive providers, submission of
devices to any Dayo-operated service (none operated).
