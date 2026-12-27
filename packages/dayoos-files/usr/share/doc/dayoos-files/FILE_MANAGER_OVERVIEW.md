# Dayo File Manager Overview

Dayo File Manager (`dayo-file-manager`, CLI `dayo-files`) is a
native file manager over the **real filesystem**. It complements
**Dolphin**, which remains the shipped KDE file manager: both read
the same XDG locations and the same freedesktop Trash
(`~/.local/share/Trash`), so a file trashed in one appears in the
other.

## Layout

- **Sidebar**: Home, Desktop, Documents, Downloads, Pictures,
  Music, Videos (from `xdg-user-dir`), plus Recent, Trash, and
  saved Network locations.
- **Tabs + split panes**: multiple tabs, each pane navigable;
  back navigation follows the parent chain.
- **Views**: file list with icon rendering from the system icon
  theme (`QIcon.fromTheme`).
- **Path bar / search box**: type a path to jump; search walks
  the current folder live (see `FILE_SEARCH_AND_INDEXING.md`).

## Operations

Selection (including extended multi-select), double-click open
(via the system handler for the user's explicit click only),
drag-and-drop between panes (copy vs move is asked, never
assumed), copy/cut/paste, rename, duplicate, move to Trash,
restore, create folder/file, and Properties (size, timestamps,
permissions, ACL summary, safe preview metadata).

Nothing is executed implicitly: opening a file happens only on
your double-click, and unknown formats are never auto-opened by
previews.

## CLI parity

Every GUI action exists in `dayo-files` (`ls`, `cp`, `mv`,
`rename`, `duplicate`, `mkdir`, `touch`, `trash`,
`trash-restore`, `properties`, …). Destructive or permanent
actions require `--yes` on the CLI and a dialog in the GUI.

See also: `FILE_OPERATIONS.md`, `FILE_PREVIEW.md`.
