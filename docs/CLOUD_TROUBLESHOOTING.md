# Cloud Troubleshooting

Start with `dayo-cloud doctor` (tool presence) and
`dayo-cloud status` (configured vs not). Most "failures"
are unconfigured features reporting honestly.

## Dayo ID

| Symptom | Likely cause / fix |
|---|---|
| `not_configured` | Set issuer + client ID: `dayo-cloud account configure --issuer … --client-id …` |
| authorize-url works, exchange fails | Code expired/single-use, or verifier/redirect mismatch — regenerate the URL and exchange promptly with the *printed* verifier |
| Tokens not persisted after reboot | No Secret Service available → memory-only by design; unlock/start KWallet/GNOME Keyring, or accept session-only tokens |
| Sign-out but issuer session persists | Dayo revoked its refresh token locally/at issuer; browser/IdP sessions are the issuer's domain |

## File sync

| Symptom | Fix |
|---|---|
| `sync run` refuses | Disabled or paused — enable in Cloud Manager → Sync, `sync resume` |
| `offline: true`, queue grows | Provider unreachable; check WebDAV URL/credentials or folder mount; re-run after reconnect |
| Conflicts pile up | `dayo-cloud sync conflicts`, resolve per path `keep-local/keep-remote/keep-both` |
| File skipped | Over `max_file_mb` or unreadable — see `sync plan` skipped list |

## Sharing

| Symptom | Fix |
|---|---|
| No devices found | Receiver must be listening (`share receive`); same subnet; UDP 53317 allowed |
| Pairing rejected | Code mismatch — compare the 6 digits on both screens |
| Accepted but file missing | Hash mismatch discards the file by design; re-send; check audit log |

## Backup upload

Refusals are deliberate: unverified or non-Dayo backups
are never uploaded. Run Phase 6 verification in the
Backup Manager, then retry. Remember uploads are not
encrypted by Dayo — use restic for encrypted copies.

## Remote access

`remote status` OFF is the normal state. `enable`
without `--yes` exits 3 by design. If a health request
was refused, check the audit log (`remote audit`) — it
records allowed and refused requests alike.

## AI explanations

`dayo-cloud explain <topic>` uses Phase 17 read-only.
With no AI provider enabled it falls back to built-in
status text — that is expected, not an error.
