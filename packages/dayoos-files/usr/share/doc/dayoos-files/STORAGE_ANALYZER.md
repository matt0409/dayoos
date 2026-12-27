# Storage Analyzer

The analyzer (`dayo-files analyze|largest|duplicates`, Storage
Center > Storage Analyzer) answers "what is using my disk?"
from real file metadata:

- **Usage tree** — total bytes, file count, per-error list, and
  top-level folder sizes under the chosen root (default: your
  home). Symlinks are not followed.
- **Largest files** — top N files by size, optionally with a
  minimum-size threshold (`larger than 1 GB`).
- **Old files** — files not modified within N days, per
  directory (e.g. Downloads older than 1 year).
- **Duplicates** — same-size files are hashed with **SHA-256**;
  only full-hash matches are reported as duplicates, grouped
  with the wasted bytes. Hashing streams in bounded chunks and
  can be cancelled.

## Sortability & export

Results are returned as structured JSON from the CLI (sort by
`size`, `path`, `mtime` client-side) and as readable lists in
the GUI. Everything is read-only: analysis never moves,
renames, or deletes a file.

## Limits

Unreadable entries appear in `errors` with their paths; the
analyzer does not stop at the first failure. Very large trees
are walked lazily per operation (no full preload).
