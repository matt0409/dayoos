# Dayo OS Phase 21 Report — Cloud Ecosystem & Device Synchronization

**Status: IMPLEMENTED as an optional, off-by-default client layer.
Overall Dayo OS remains NOT READY** (C1 no ISO/boot/install
evidence, C2 GUIs never rendered, H1–H3 unchanged).
PR: [#14](https://github.com/matt0409/dayoos/pull/14) (commit
`8ca8335`, 49 files, +5438/−5). Regression: **447/447**
(409 prior + 38 new). No tag, no release.

## §22 implementation report (21 items)

1. **Architecture** — separate `dayoos-cloud` package:
   `dayo_cloud` library (config/credentials/audit/account/
   devices/providers/sync_engine/settings_sync/backup_link/
   sharing/clipboard/remote/engine), `dayo-cloud` CLI, Dayo
   Cloud Manager GUI. Core OS untouched; removable without
   loss. See `CLOUD_ARCHITECTURE.md`.
2. **Dayo ID** — OIDC *client only* (discovery, Authorization
   Code + PKCE S256, exchange, userinfo, revocation on
   sign-out). **No Dayo-operated backend exists or is
   invented**; functions needing one are labelled
   deployment-required. Tokens: Secret Service or
   memory-only — deliberately no plaintext file fallback.
   Registration happens at the user's issuer; Dayo collects
   no passwords.
3. **Providers** — LocalFolder (real, tested) and WebDAV
   (real `http.client` implementation; tested against a
   local stub incl. a borrow-path sync test; real
   Nextcloud interop NOT TESTED). S3 / Google Drive /
   OneDrive: documented contracts, **NOT IMPLEMENTED**.
4. **Device sync** — persistent local identity, rename,
   paired registry (only real LAN contact creates entries,
   with real last-seen), unpair/revocation locally +
   issuer-side session revocation via sign-out. Registration
   payload built locally; delivery needs a user-configured
   issuer endpoint (none operated by Dayo).
5. **Settings sync** — per-category toggles
   (kde_globals/fonts/wallpaper), versioned bundle,
   preview-first with revision/conflict reporting,
   confirmed apply only, local backup taken first,
   rollback by restoring the timestamped copy.
6. **Cloud backup** — Phase 6 destinations reported; WebDAV
   upload gated on Phase 6 SHA-256 verification
   (unverified refused — tested); local copies never
   deleted. Encryption honestly reported as NOT performed
   by Dayo (restic/borg absent; documented user option).
7. **File sync** — three-way content-hash engine; states
   Synced/Upload pending/Download pending/Conflict/
   Paused/Failed/Offline all exercised in tests; conflicts
   preserve both sides (keep-both copies), explicit
   resolutions keep-local/keep-remote/keep-both; deletes
   propagate only when the other side is unchanged; local
   files never deleted; offline queue persisted; pause
   refuses runs. Metadata preserved where the provider
   allows (size/hash); timestamps are provider-level.
8. **LAN sharing** — UDP discovery (53317), TCP transfer
   (53318), 6-digit pairing codes (constant-time compare),
   explicit receiver acceptance, SHA-256 verification
   (mismatch discards), basename sanitisation (traversal
   refused — tested), collision renaming, never
   auto-executed, 2 GiB cap. Loopback-tested; cross-device
   LAN NOT TESTED. Not wire-compatible with LocalSend/
   KDE Connect (documented).
9. **Clipboard & notifications** — toggle-gated, paired
   channel only; sensitive-content classifier refuses
   passwords, bearer tokens, private keys, API-key shapes,
   card numbers, secret assignments (tested); notification
   inbox in Cloud Manager. Passwords/tokens never synced.
10. **Remote device management** — paired health-report
    requests served only when user-enabled: read-only
    Phase 19 summary, logged either way. No commands, no
    files, no remote root, no silent control.
11. **Remote access** — policy + tool presence (`ssh`/
    `sshd`/`wg`) reported honestly; confirmation-gated
    enable (CLI rc 3 without `--yes`, tested); **Dayo opens
    no listener**. SSH/WireGuard/Tailscale/RustDesk
    documented as user-run options; NOT TESTED end-to-end.
12. **Cloud Manager GUI** — 8 tabs (Dayo ID, Devices, File
    Sync, Settings Sync, Cloud Backup, LAN Sharing, Remote
    Access, Privacy & Audit), Worker-thread offloads,
    confirmation dialogs. PyQt6 absent in sandbox:
    compiled, **never rendered**.
13. **Security Center integration** — per-feature toggles,
    credential-backend status, audit log (account, sync,
    settings, backup, share, clipboard, remote, privacy
    events; never secrets), honest encryption status,
    sign-out/revocation flows; deletion workflow documented
    (issuer-side account + local state removal).
14. **Offline-first** — all defaults off; provider failures
    degrade to queued + honest status; desktop never
    blocked; cloud fully disable-able; Dayo ID never
    mandatory. Tested: disabled/paused refusal, offline
    queue path.
15. **Conflicts** — simultaneous edits, both-changed,
    deletes (both directions, guarded), offline edits,
    interrupted transfers (partial upload reported, local
    untouched), duplicate names (conflict copies +
    `-N` suffixes), clock differences (content hashes,
    not timestamps, decide — no older-over-newer silent
    overwrite is possible in the planner).
16. **Providers honesty** — nothing claimed "supported"
    without auth+transfer+error+permission tests;
    Google/OneDrive only ever via authorized APIs per
    terms (future work, gated on real test accounts).
17. **AI assistance** — `dayo-cloud explain <topic>` via
    Phase 17, read-only status text only, no file contents,
    no cloud action; falls back to built-in text when no
    provider is enabled.
18. **ISO** — `dayoos-cloud` in both package lists,
    `build.sh` regex, SBOMs regenerated (trixie 120 /
    resolute 119), Phase 16 count test bumped. Ships code
    only: no endpoints, credentials, or user data; cloud
    unconfigured by default in live + installed sessions.
    ISO build/boot NOT TESTED (no Docker/QEMU/KVM here).
19. **Testing** — 38 tests: config defaults, PKCE/discovery/
    exchange/sign-out vs stub issuer, token-not-on-disk,
    device registry, sync (upload/download/conflict both
    preserve paths/remote-delete-never-local/local-delete/
    keep-remote/disabled/paused/oversize), WebDAV stub
    (PUT/GET/PROPFIND/DELETE/traversal/sync-over-DAV),
    sharing (correct-code/wrong-code/user-reject/
    sanitisation/classifier/toggles), settings
    (export/preview/apply+backup/confirmation gate), remote
    policy gates, verified-backup upload + unverified
    refusal, CLI exit codes. Disposable stub data only.
20. **Documentation** — 14 portal docs (overview, Dayo ID,
    architecture, device sync, settings sync, cloud backup,
    file sync, sharing, remote access, security, privacy,
    providers, offline, troubleshooting) + Phase 21 audit
    + this report; README/CHANGELOG/KNOWN-LIMITATIONS
    updated; link sweep clean.
21. **Branch/commits** — session branch `arena/3488905e-dayoos`;
    PR #13 (Phases 17–20) already merged to `main` (`f006fef`);
    Phase 21 is commit `8ca8335` in PR #14 vs `main`. No
    force-push, no release, no secrets (sweep-verified).

## Explicit not-implemented / not-supported

- Dayo-operated account/storage/relay backend — does not
  exist; NOT IMPLEMENTED (by brief, deliberately).
- S3, Google Drive, OneDrive providers — NOT IMPLEMENTED
  (documented contracts).
- Encrypted cloud backup by Dayo — NOT IMPLEMENTED;
  restic/borg user-managed option documented.
- Background/auto sync daemon — deliberately absent;
  runs are explicit.
- Remote shell/desktop control by Dayo — NOT SUPPORTED
  (policy layer only; no listener, no root).
- LocalSend/KDE Connect wire compatibility — NOT SUPPORTED
  (own documented protocol).
- Real Nextcloud/server interop, cross-device LAN,
  WireGuard/SSH sessions, GUI rendering, ISO boot —
  NOT TESTED in this sandbox.

## Still NOT READY

C1 (ISO build/boot/install evidence) and C2 (GUI rendering)
carry over, plus H1 arm64, H2 Secure Boot, H3 enforcement —
all unchanged. Next evidence needed: a disposable-VM boot
pass including Dayo Cloud Manager renders, a real
Nextcloud/WebDAV interop test with a disposable account,
and a two-machine LAN pairing/transfer test.
