# Storage Cleanup

Cleanup is a **preview-first** workflow in the Storage Center
Cleanup tab and `dayo-files cleanup`:

1. **Preview** — candidates with sizes: Trash contents,
   user cache (`~/.cache`) subdirectories, thumbnail cache,
   old Downloads (by age). Nothing is touched.
2. **Select** — pick candidate ids explicitly (GUI dialog /
   `--apply id,id`). Personal documents are **never**
   candidates and are never auto-selected by age, name pattern,
   or any other heuristic.
3. **Confirm** — the dialog/CLI states the total bytes and
   warns that deletion is irreversible (Trash emptying) or
   regenerable (cache).

## What is deletable

- Trash: emptied only with confirmation (`empty_trash`).
- Your own user cache directories: deleted unprivileged;
  caches regenerate.
- System caches (`/var/cache`, package caches): listed for
  information with `deletable: false` — use `sudo`/the owning
  tool (e.g. `apt clean`) — Dayo never escalates silently.

## Iron rules

- No filename-pattern deletion, ever.
- No deletion of Documents/Downloads/photos by default — old
  Downloads are *listed* for your decision, not queued.
- Every deletion is audited (path + bytes, no contents).
- `rm --yes` in the CLI is the only permanent-delete path and
  refuses home-relative escapes (see `FILE_OPERATIONS.md`).
