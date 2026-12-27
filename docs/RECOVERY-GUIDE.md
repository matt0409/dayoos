# Dayo OS Recovery Guide

Practical recovery paths using only mechanisms Dayo actually
ships. (Pre-release note: these flows are implemented and
unit-tested; first real-machine recovery awaits host
verification — see `docs/KNOWN-LIMITATIONS.md`.)

## Boot to the recovery entry

At the GRUB menu choose **“Dayo OS recovery tools”** (or the
serial-console entry on headless systems). The recovery mode
boots the live system with shell access; Dayo Backup & Recovery
can then restore configurations and data. Normal boots are
unaffected by the recovery service's presence (it requires
`dayoos.mode=recovery`).

## Restore a backup

1. Boot the live ISO (or recovery entry).
2. Open **Dayo Backup** (live session) or run browsing via
   `dayo-backup` CLI.
3. Pick the backup (personal files or system config; encrypted
   Borg archives prompt for *your* passphrase — Dayo never
   stores it).
4. Restore to a scratch location first when in doubt; restores
   always ask for confirmation with a safety copy of anything
   they would overwrite.

## Firewall locked you out?

Security Center records the previous `/etc/nftables.conf` before
every apply. From a local login or the recovery shell:
`dayo-security firewall restore --yes` (administrator will be
asked). Existing connected sessions are never dropped by an
apply; only *new* inbound connections are filtered.

## After a failed update

- **btrfs installs**: roll back via Dayo Backup's Btrfs snapshot
  listing (snapshots are taken through the backup tooling where
  supported) — see Update Center's rollback guidance.
- **ext4 installs**: there is no filesystem rollback; use the
  pre-update `/etc` config backup (Update Center offers it) and
  apt history to re-pin/remove the offending package, then
  re-check with `dayo-updates check`.

## Forgotten password / locked account

Boot the live ISO, mount the installed system in Files/Live
tools, and use standard `chroot` + `passwd` from the live shell
(physical access is the trust boundary here — this is also why
disk encryption matters; see Security Center → Encryption &
Integrity for detection and guidance).

## Reinstall without losing home data

Boot live → installer → **manual partitioning**: keep your
existing `/home` partition unformatted and mount it at `/home`.
Dayo's installer safety layer will warn before anything
destructive. A current backup (above) is strongly recommended
before any repartitioning.
