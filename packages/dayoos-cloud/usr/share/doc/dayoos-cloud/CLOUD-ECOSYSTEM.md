# Dayo Cloud Ecosystem (in-package pointer)

Optional cloud & device synchronization for Dayo OS. Ships
**disabled and unconfigured**; Dayo operates no account or
storage backend. Full documentation in the repository
`docs/`:

- `DAYO_CLOUD_OVERVIEW.md`, `DAYO_ID.md`, `CLOUD_ARCHITECTURE.md`
- `DEVICE_SYNCHRONIZATION.md`, `SETTINGS_SYNCHRONIZATION.md`
- `CLOUD_BACKUP.md`, `FILE_SYNCHRONIZATION.md`
- `DEVICE_FILE_SHARING.md`, `REMOTE_ACCESS.md`
- `CLOUD_SECURITY.md`, `CLOUD_PRIVACY.md`
- `PROVIDER_INTEGRATION.md`, `OFFLINE_OPERATION.md`
- `CLOUD_TROUBLESHOOTING.md`

```bash
dayo-cloud status                 # honest configured/unconfigured state
dayo-cloud doctor                 # tool presence (curl/ssh/wg/rclone/restic…)
dayo-cloud account status         # Dayo ID: not_configured by default
dayo-cloud sync status            # file sync off by default
```

GUI: **Dayo Cloud Manager** (separate toggles per feature).
