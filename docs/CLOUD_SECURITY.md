# Cloud Security

## Transport

- WebDAV providers should use `https://` URLs (TLS is the
  server's job; Dayo does not silently downgrade — the
  URL you configure is the URL used, and `http://` shows
  up verbatim in status so you can see it).
- LAN sharing is plaintext TCP on your local network
  with pairing-code gating and SHA-256 integrity. The
  pairing code is an authorization gate for your LAN,
  not encryption; use it on networks you trust, or pair
  over a VPN you control.

## Credentials & tokens

- Dayo ID tokens: Secret Service (keyring) or memory
  only. **Never** plaintext files, configs, logs, or
  audit records. Sign-out revokes at the issuer when
  advertised and always clears locally.
- WebDAV passwords: same credential store
  (`webdav:<username>` key). Never written to
  `cloud.json`.
- No hardcoded credentials, endpoints, or secrets
  anywhere in the package (enforced by review + grep
  sweeps in the phase test run).

## Data at rest

- Config saved atomically with 0600; data/state dirs
  0700. The audit log records action names and metadata
  (counts, names), never tokens or file contents.
- Settings backups (pre-apply copies) live under your
  data home with the same permissions.

## Revocation & deletion

- Device/session revocation: at your OIDC issuer for
  Dayo ID sessions; locally via `devices unpair`.
- Account deletion workflow: at your issuer (Dayo holds
  no account to delete). Locally, sign out + remove the
  issuer from config + unpair devices.

## Backup encryption status

Reported honestly per destination: if restic/borg are
absent, Dayo says plainly that uploads are **not**
encrypted by Dayo. It never claims encryption it did not
perform. (See `CLOUD_BACKUP.md`.)

## Audit

`cloud-audit.jsonl` records: account configure/sign-out,
sync pause/resume, settings export/apply, backup
upload/refusal, share offers/accept/reject/receive,
clipboard refusals, remote-policy changes and health
requests, privacy saves. Review it any time:

```bash
dayo-cloud remote audit     # remote.* slice
# full log: ~/.local/share/dayoos/cloud/cloud-audit.jsonl
```
