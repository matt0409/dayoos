# Dayo Automatic Recovery

Guided recovery in the Maintenance Center (Recovery tab)
and on the CLI. The flow is fixed:

**detect → collect evidence → explain → propose allowlisted
repairs → recovery point → confirm → execute (pkexec for
admin repairs) → re-detect to verify → recovery log**

Detection is read-only. Repairs are a closed allowlist
mapped to fixed commands — there is no path from a detector
(or an AI explanation) to arbitrary shell commands.

## CLI

```bash
dayo-maintenance recover                       # detect + explain
dayo-maintenance repair broken-packages repair-packages --yes
dayo-maintenance recovery-points               # list points
dayo-maintenance recovery-log                  # every attempt + verification
```

## Detected issues and their repairs

| Issue | Detection | Offered repair |
|---|---|---|
| `broken-packages` | `dpkg --audit` non-empty (critical) | `repair-packages`: `pkexec dayo-updates repair --yes` (dpkg --configure -a + apt-get -f install) |
| `failed-services` | failed units present (warning) | `restart-failed-services`: `systemctl --user reset-failed` (clears failed markers; units are not force-started) |
| `low-disk` | storage warning/critical | `reclaim-cache`: confirmed tmp-clean + app-cache-clean |
| `root-readonly` | root filesystem read-only (critical) | manual steps only (recovery boot + fsck) — never auto-repaired |
| `failing-disk` | SMART FAIL (critical) | manual: back up, replace drive — hardware failure is explained, never "repaired" in software |
| `backup-overdue` | no recent/verified backup | opens Backup Manager |
| `update-interrupted` | package-manager lock held | `repair-packages` (after ensuring no real update is running) |
| `pending-security-updates` | Update Center state | opens Update Center |
| `network-down` | no interface up | manual steps (Connections settings / NetworkManager restart) |
| `boot-errors` | error-severity journal lines | manual: Diagnostics → Boot logs |

## Recovery points

Before any repair, readable config files (`/etc/fstab`,
`/etc/hosts`, `/etc/apt/sources.list` — the allowlist in
`recovery.py`) are copied into a timestamped, user-private
(`0700`) directory under the data home with a
`manifest.json`. Bounds: at most 200 files / 50 MiB.
Files the user cannot read are listed as **skipped** in the
manifest — never silently claimed as backed up. System-wide
backups are the Backup Manager's job (admin profiles).

Restore a file manually:
`cp <data-home>/recovery-points/<stamp>-<label>/<file> <dest>`
(with sudo for system paths).

## Verification

After executing, detection re-runs. `verified: true` means
the issue no longer appears. The recovery log records the
issue, repair, recovery point, skipped files, return code
and verification result for every attempt.

## What recovery cannot do

- Fix failed hardware (SMART FAIL, I/O errors): the
  framework says so and directs you to backup + replacement.
- Repair a mounted root filesystem.
- Recover data deleted outside backups, or undo a
  completed, verified package upgrade beyond what dpkg
  repair/update rollback guidance (UPDATE-RECOVERY.md)
  supports.
- Run without your confirmation: `repair` without `--yes`
  (CLI) or without the dialog (GUI) refuses, exit code 3.
