# Cloud Storage (integration with Phase 21)

Dayo Files does not implement a second sync engine. Cloud
status is **delegated to Dayo Cloud Manager (Phase 21)**,
which owns providers (rclone-based remotes, Nextcloud,
Syncthing-style links), authorization, sync queues, and
conflict handling.

## What Files shows

`dayo-files cloud` and the Storage Center Network & Cloud tab
display the Phase 21 pointer summary: engine availability and
the top-level status keys, with the explicit note that full
sync/conflict/queue state lives in Dayo Cloud Manager.

## Rules inherited from Phase 21

- Authorization is explicit and per-provider; Files never
  triggers a login.
- Sync is never silent: Files performs no upload, download,
  or conflict resolution on its own. (Dayo Files has no
  "upload this folder" action at all.)
- Conflicts surface in Cloud Manager for your decision —
  never last-writer-wins by default.
- Local browsing of an already-synced folder is ordinary
  filesystem access; changes you make there sync only through
  Phase 21's rules.

If the Phase 21 engine is not importable, Files says so
plainly instead of inventing a status.
