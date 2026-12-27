# Dayo Update Recovery

Phase 19 builds on the Phase 11 Update Center. This page is
the contract between them: what protects an update, how an
interrupted update is detected, and what recovery is (and
is not) possible.

## Before an update (Update Center + Health Center)

- `dayo-updates overview` and the Health Center both read
  the same facts: pending security updates, package-manager
  lock, last check / last successful update, reboot-needed.
- `dayo-maintenance` health checks add: broken package
  state (`dpkg --audit`), disk-space thresholds, backup
  age. Fix a **critical** health item before updating —
  the Update Center guidance says so explicitly.

## Transaction evidence

- apt/dpkg keep their own logs (`/var/log/apt/`,
  `/var/log/dpkg.log`). Interruption shows up there and in
  `dpkg --audit`.
- Update Center state records last check and last
  successful update; a lock held by a dead process is
  reported as `update-interrupted` by recovery detection
  (AUTOMATIC-RECOVERY.md).

## Repairing an interrupted update

```bash
dayo-maintenance repair broken-packages repair-packages --yes
# equivalent to: pkexec dayo-updates repair --yes
# which runs: dpkg --configure -a ; apt-get -f install
```

First make sure no real update is still running
(`ps aux | grep -E 'apt|dpkg'`). Never delete
`/var/lib/dpkg/lock*` by hand while a process may be alive.

## Snapshots: the honest picture

| Mechanism | Support on Dayo's default install |
|---|---|
| Btrfs snapshots (snapper-style) | **Not default.** Detected when the root filesystem is Btrfs; the Update Center exposes capability + rollback guidance, it does not promise it. |
| Timeshift | Not installed by default; usable manually on rsync/Btrfs installs at the user's choice. |
| OSTree / transactional atomic updates | **Not supported** — Dayo is a conventional Debian package system; no atomic rollback is claimed. |
| Verified backups (Phase 6) | **Default rollback path.** A recent verified backup is the recovery point for updates (BACKUP-VERIFICATION.md). |

So: maintain a current backup before major updates. If a
Btrfs root is present, `dayo-updates` reports snapshot
capability truthfully; on ext4 it says backups are the
mechanism. No kernel or package is auto-downgraded by
Dayo tooling; downgrades, when needed, are manual
`apt-get install <pkg>=<version>` operations after
checking compatibility (KERNEL-MAINTENANCE.md).

## After an update

1. Health Center: packages, services, boot checks green?
2. `dayo-maintenance recover` — anything new?
3. If a service failed: Diagnostics explains the journal
   lines; `systemctl --user reset-failed` clears markers
   (recovery repair `restart-failed-services`).
4. Verify the newest backup still verifies
   (`dayo-maintenance verify-backups`).
