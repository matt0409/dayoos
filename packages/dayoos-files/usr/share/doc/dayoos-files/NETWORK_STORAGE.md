# Network Storage

Saved locations (`dayo-files netloc …`, Storage Center >
Network & Cloud) support SMB, NFS, SFTP, and WebDAV **URLs**.

## Credential rule (absolute)

Dayo stores **host/path/kind only**. A URL containing a
password (`smb://user:pass@host/...`) is rejected at save
time. Credentials are entered into the mounting tool
(`mount.cifs` helpers, Plasma NetworkManager secrets, your
SSH agent) — never into Dayo config, audit logs, or argv you
can read back later.

## Status & plans

- `location_status()` matches saved hosts against live
  `/proc/mounts` sources: mounted-at path or "not mounted" —
  derived from the kernel, not from a Dayo-side guess.
- `mount_plan()` builds the exact command per kind
  (`mount -t nfs`, `mount -t cifs`, `sshfs`, `rclone mount`
  for WebDAV) with `executed: false` and the tool-presence
  fact. Plans are printed for your administrator terminal;
  Dayo does not perform privileged mounts itself.
- Remove requires confirmation (`--yes` / dialog).

## Browsing

Once mounted by your tool/KDE, network shares are ordinary
directories: browse, search (live walk), and preview with the
same rules as local files. Indexing never includes network
paths (see `FILE_SEARCH_AND_INDEXING.md`).

Trust note: a saved location is a bookmark, not a trust
decision — Dayo never auto-mounts, never auto-connects on
boot, and never prompts for credentials.
