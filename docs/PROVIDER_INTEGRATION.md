# Provider Integration

Providers are the only way data leaves/enters Dayo Cloud.
Two are implemented; the rest are documented contracts,
explicitly **NOT IMPLEMENTED** until auth + transfer +
error + permission behaviour is actually tested.

## Implemented

### LocalFolderProvider (real)

A directory you choose — typically a folder your existing
cloud client (Nextcloud desktop, Syncthing, rclone mount,
…) already syncs, or a plain folder. `list/read/write/
delete/stat` over filesystem paths with traversal
refusal. This is the safest default and fully tested.

### WebDAVProvider (real, stub-tested)

Standard WebDAV via `http.client`: `PROPFIND` (recursive
listing), `GET`, `PUT` (with `MKCOL` parent creation),
`DELETE`. Basic auth from the credential store
(`webdav:<username>`). Tested against a local stub server
in the test suite; **against a real Nextcloud/server it
is NOT TESTED** — Nextcloud is supported by configuring
its WebDAV URL (`https://host/remote.php/dav/files/<user>/`),
which is the documented, supported Nextcloud interface.

## Documented contracts (not implemented)

| Provider | Contract needed before claiming support |
|----------|------------------------------------------|
| Amazon S3 / S3-compatible | SigV4 signing via an established library, bucket credentials in Secret Service, multipart for large objects, error mapping (403/404/throttle), permission tests |
| Google Drive | Authorized OAuth client per Google API terms, Drive API v3 resumable uploads, token refresh, scope-limited (`drive.file` preferred), terms review |
| Microsoft OneDrive | Authorized OAuth client per Microsoft identity platform terms, Graph upload sessions, refresh rotation |
| Object storage via rclone | rclone present + user-configured remote; Dayo would shell out only with explicit user config (rclone is not bundled) |

Rules for any future provider (from the Phase 21 brief):
implement auth, transfer, and error handling first; test
against real (disposable) accounts; never store provider
secrets anywhere but the credential store; respect each
provider's terms; do not claim "supported" until those
tests pass.

## Choosing

- Already run Nextcloud? → WebDAVProvider over HTTPS.
- Prefer an existing sync client? → LocalFolderProvider.
- Need encrypted off-site backups? → restic to any
  provider yourself (`CLOUD_BACKUP.md`).
