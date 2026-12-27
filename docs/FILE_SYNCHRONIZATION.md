# File Synchronization

File sync is a three-way, content-hash sync between a
local root (folders you choose) and your provider
(LocalFolder or WebDAV), computed against the last-synced
state (`sync-state.json`). It runs only when you enable
it and invoke it (`dayo-cloud sync run` or Cloud Manager
→ Run sync). There is no background daemon.

## States

| State                | Meaning |
|----------------------|---------|
| Synced               | local == remote == last-sync hash |
| Upload pending       | local changed/new since last sync |
| Download pending     | remote changed since last sync |
| Conflict             | both sides changed since last sync |
| Paused               | engine refuses to run (`sync.paused`) |
| Failed               | per-item error recorded in history |
| Offline              | provider unreachable → items queued |

## Conflicts (both sides preserved)

Default `keep-both`: the local version stays, the remote
version is saved next to it as
`<name>.conflict-<device>-<timestamp><ext>` and uploaded
for safekeeping. Explicit resolutions:

```bash
dayo-cloud sync resolve <path> keep-local
dayo-cloud sync resolve <path> keep-remote
dayo-cloud sync resolve <path> keep-both
```

(The losing side is always preserved as a conflict copy.)

## Deletes & safety

- **Local files are never deleted by sync.**
- A remote deletion propagates only when the remote copy
  still matches the last-sync hash; otherwise the local
  file is re-uploaded instead.
- A local deletion propagates to the remote only when the
  remote is unchanged since last sync.
- Oversized files (per `max_file_mb`) and unreadable items
  are skipped with reasons, never fatal.
- Interrupted runs: per-item errors land in
  `sync-history.jsonl`; re-running converges safely
  because state updates per item.

## Offline & queue

When the provider is unreachable, planned mutations are
persisted to `sync-queue.json` and replayed on the next
successful run. Pausing (`sync pause`) refuses runs
outright. Bandwidth limiting is provider/transport-level
(HTTPS servers, mounted folders) — Dayo applies no hidden
throttling and claims none.

```bash
dayo-cloud sync status | plan | run | pause | resume | history
```
