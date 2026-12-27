# File Operations

Implemented in `dayo_files/ops.py`; all operations act on the
real filesystem and are audited (path + counts only, never file
contents) to `~/.local/share/dayoos/files-audit.jsonl`.

## Core operations

| Operation | CLI | Safety |
|---|---|---|
| List | `ls <dir> --hidden` | read-only |
| Copy | `cp <src...> <dest-dir>` | never overwrites; `--rename-conflicts` opts into `(copy N)` names |
| Move | `mv <src> <dest>` | same-volume rename or cross-volume copy+remove; never overwrites silently |
| Rename | `rename <path> <new-name>` | refuses names with `/`; refuses collisions |
| Duplicate | `duplicate <path>` | `name (copy)`, `name (copy 2)`, … |
| Create | `mkdir` / `touch` | refuses existing targets |

## Trash (freedesktop specification)

`trash`, `trash-list`, `trash-restore`, `trash-empty` follow the
freedesktop Trash spec: items move to
`~/.local/share/Trash/files/` with a `.trashinfo` sidecar holding
the original absolute path and deletion time. Restore recreates
the original path (parent recreated if needed) and refuses to
overwrite whatever now lives there.

`trash-empty` requires explicit confirmation (`--yes` / dialog)
and is **permanent**.

## Permanent deletion

`rm <path> --yes` is the only permanent delete. The engine
refuses `/`, your home directory itself, system directories
(`/etc`, `/boot`, `/usr`, …), and any ancestor of your home —
permanent deletion is for files inside your own work areas,
never for the filesystem structure itself. Prefer Trash
whenever possible.

## Cancellation & progress

Operations accept a cancel event; the engine checks it between
entries/files so a long copy of a large tree stops cleanly
(partial results are reported, never hidden). The GUI runs long
operations off the UI thread.

## Symlinks

Symlinks are listed with their target and are never followed by
default for delete/duplicate operations. Broken symlinks are
reported as-is.
