# File Permissions

Inspection and modification use native Linux APIs
(`stat`, `pwd`/`grp`, `chmod`, `getfacl` when present).

## Inspect

`dayo-files perms <path>` shows owner/group (resolved names),
UID/GID, octal mode, rwx triplets per class, setuid/setgid/
sticky flags, and ACL entries when `getfacl` (acl package) is
installed. Without `acl`, Dayo says the tool is absent and
shows mode bits — it does not invent ACLs.

## Modify

`dayo-files chmod <path> <mode> --yes [--recursive]`

- Modes: octal (`755`, `0640`) or simple symbolic (`u+x`,
  `g-w`, `a+r`).
- Confirmation is mandatory; recursive changes need the
  explicit recursive flag on top (`--yes --recursive`),
  because one mode is applied to every entry — mixed trees
  should be re-inspected afterwards.
- **Critical system paths are refused outright**: `/etc`,
  `/boot`, `/usr`, `/bin`, `/sbin`, `/lib`, `/sys`, `/proc`,
  `/dev`, `/run`. Use administrator tools for those.

## Ownership

`chown` needs root. Dayo emits a **plan only**
(`dayo-files chown-plan <path> <owner>`) printing the command
for `pkexec`/an administrator terminal — it never elevates or
prompts for your password itself.

## Diagnostics

"Permission denied" errors are explained by the AI intent
engine (`dayo-files explain ...`) with ownership/mode context
from the same APIs — explanation only, no automatic chmod.
