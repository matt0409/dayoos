# Dayo Recovery Troubleshooting

Symptom-first guide. Detection commands are read-only;
run them in order before changing anything.

## "Something is wrong" — start here

```bash
dayo-maintenance status        # 15 measured checks
dayo-maintenance recover       # detected issues + explanations
dayo-maintenance diagnostics   # failed units + explained errors
```

## Broken packages / interrupted update

Symptoms: apt errors, health `packages: critical`.
Fix: ensure no update is running, then
`dayo-maintenance repair broken-packages repair-packages --yes`
(dpkg --configure -a + apt-get -f install via pkexec).
Still broken → Diagnostics (packages) shows the audit
output; see UPDATE-RECOVERY.md.

## Service failed

Health `services: warning`, or Diagnostics lists units.
`systemctl --user reset-failed` clears markers (recovery
repair `restart-failed-services`). A unit that failed for
a real reason (bad config, missing device) will fail
again — read its journal:
`journalctl -u <unit> -b --no-pager | tail -50`.

## Low disk

`dayo-maintenance reclaim` measures temp/cache by age.
Run the cleanup tasks (confirmed) or the `reclaim-cache`
repair. Never delete Documents/Downloads by hand via
maintenance tooling — it will refuse; free space yourself
or extend retention knowingly in config.

## It won't boot (or boots to a black screen)

1. GRUB menu → **safe graphics** entry (nomodeset).
2. Still failing → **recovery mode** entry (single-user),
   then `journalctl -b -1 -p err`.
3. GRUB itself broken/missing → live ISO rescue shell:
   `dayo-maintenance boot-plan /dev/sdX` for the exact
   commands, then `boot-repair … --yes` from the live
   session (BOOT-RECOVERY.md has the BIOS caveat).

## Root filesystem read-only / filesystem errors

Health `filesystem: critical` or ext4 errors in dmesg.
Back up from the live ISO first. Check the **unmounted**
filesystem (recovery entry or live ISO):
`e2fsck -n <device>` reports; a repairing run happens
only unmounted and backed up (STORAGE-HEALTH.md).
Persistent I/O errors + SMART warnings = failing drive:
replace it.

## Backup overdue / verification failed

Health `backup: warning`. Check destinations exist
(`dayo-maintenance verify-backups` reports per-destination
detail). A failed file check means that backup copy is
damaged — keep older backups, make a fresh verified one;
never overwrite the last good backup with an unverified
run (BACKUP-VERIFICATION.md).

## Repeated app crashes

Crashes tab lists programs and repeats. Update/reinstall
the app; check Diagnostics for storage errors. Enable
coredumps (`sudo apt install systemd-coredump`) for
signal-level detail (CRASH-REPORTING.md).

## Network down

No interface up in Devices/Network. Check cable/Wi-Fi in
Settings → Connections; restart NetworkManager from a
terminal if needed. Diagnostics explains DNS/route errors.

## Scheduled maintenance didn't run

`dayo-maintenance schedule status` (timers installed?
last/next?). Check `systemctl --user status
dayo-maintenance-daily.timer`. Headless machines need
`loginctl enable-linger` (manual). Failed tasks are in
`dayo-maintenance history`.

## Notifications flooding or silent

Per-category toggles + `throttle_minutes` in
`~/.config/dayoos/maintenance.json` → `notifications`.
Reset throttle state by deleting
`<data-home>/notify-state.json`.

## When in doubt

Export a redacted diagnostics report
(`dayo-maintenance diagnostics --export ~/diag.json`) —
redaction is on by default — and attach it to a bug
report at https://github.com/matt0409/dayoos/issues.
