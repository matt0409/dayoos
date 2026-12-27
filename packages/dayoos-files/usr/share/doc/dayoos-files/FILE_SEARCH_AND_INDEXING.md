# File Search and Indexing

## Live search (default)

`dayo-files search` walks approved roots in real time. Filters:
name substring (`query`), extension list, type
(file/directory/any), size range, modified-date range, and
**content search** for text-decodable files (UTF-8/ASCII samples;
binary files are skipped, never dumped).

Live search respects permissions: unreadable directories are
recorded in the `errors` list, not silently skipped, and
sensitive directories are excluded by policy (below).

## Opt-in index

Indexing is **off by default** and there is no boot daemon.
Enabling it (`dayo-files index rebuild --yes`, or the Storage
Center toggle) builds a SQLite metadata index at
`~/.local/state/dayoos/files-index.sqlite3` storing only:
name, path, size, mtime, extension, kind. **No file contents,
no network paths.**

- Approved roots default to your XDG user dirs; the index never
  walks outside them.
- Always excluded (even inside approved roots): `.ssh`, `.gnupg`,
  `.aws`, `.password-store`, GNOME/KWallet keyrings, browser
  profile directories, and the index/state directories
  themselves.
- `dayo-files index status` reports enabled/disabled, entry
  count, roots, and exclusions.
- `--indexed` search queries the index; content search is not
  part of the index (it remains a live walk).

## Evaluation vs Baloo/Tracker

KDE's Baloo already indexes for Dolphin; Dayo deliberately does
**not** run a second content indexer. The Dayo index is a small
metadata-only store for filename/size/date queries, fully under
your control, and safe to delete at any time. If Baloo is
present, you may prefer its richer results in Dolphin — Dayo
never hides that choice.

## Recent & saved searches

Every GUI/CLI filename search is remembered in
`~/.config/dayoos/files.json` (query text only) and surfaced as
suggestions; clear them by editing the file. Search history
never contains file contents.
