# Dayo Update Center — User Guide

`dayo-update-center` (GUI) / `dayo-updates` (CLI) is Dayo OS's single
place for OS updates, security patches, application updates, driver
packages, repositories and maintenance. Everything runs through the real
`apt`/`dpkg` + Flatpak infrastructure via the Dayo App Center transaction
engine (Phase 8): explicit confirmation, administrator authentication
(pkexec/polkit), one transaction at a time, structured commands, and a
recorded history. No update is ever reported done until the package
manager confirms it.

## Tabs

- **Overview** — system/release identity, last check, update counts,
  last successful update, restart-required status (from dpkg's
  `/var/run/reboot-required`). Release channel: only **Stable** exists
  (the configured distribution suites); Testing/Development are shown
  as not configured, never advertised.
- **Updates** — *Security updates* are separated and always show their
  source archive (identified by origin suite, e.g.
  `security.debian.org/debian-security trixie-security/updates`).
  A package counts as a security update only when `apt-cache policy`
  ties its candidate version to a `*-security` archive. "No security
  updates available" is reported as exactly that — not as "fully
  protected". Install security-only or all; Flatpak updates are a
  separate button (different system, different transaction).
- **Packages** — installed packages from `dpkg-query` (version, arch,
  size, Essential/Priority), archive search, details, install/remove.
  **Protected packages are refused**: Essential packages,
  Priority: required, Dayo meta-packages (`dayoos-*`) and the running
  kernel image cannot be removed here.
- **Repositories** — enabled/disabled APT repositories with signing
  (`Signed-By`) status, from the App Center engine. Enable/disable in
  place (admin); adding/removing goes through the App Center's
  validated HTTPS-gated workflow. Signature verification is never
  disabled to "fix" a repository error.
- **Maintenance** — apt cache size, orphaned packages (from
  `apt-get -s autoremove` simulation — listing deletes nothing),
  `dpkg --audit` health, lock state. Cleanup actions (cache clean,
  orphan removal, DB repair) are confirmed and admin-only.
  *Pre-update /etc backup* creates a Phase 6 system-configuration
  backup (requires root; the backup engine refuses unprivileged
  system-scope runs rather than capturing a partial copy).
- **Compatibility Runtimes** — Wine version + apt candidate (upgrade
  via apt; prefixes untouched), Proton detected-but-never-modified
  (Steam/umu-managed), Waydroid version + repository guidance, Darling
  EXPERIMENTAL.
- **History & Queue** — every App Center transaction (success/failed/
  cancelled) plus current lock state; failed transactions can be
  retried by index (same confirm+admin gates).
- **Settings** — notification preferences, check interval, and the
  schedulers below. Settings live in
  `~/.config/dayoos/update-center/settings.json`.

## Scheduling (honest mechanics)

- **Daily check (user timer)** — `dayoos-update-check.timer` runs
  `dayo-updates check --notify` once a day (±random delay). It only
  *checks and notifies* (deduplicated, settings-gated). Enable/disable
  in Settings or `dayo-updates enable-auto-check`.
- **Automatic security installs (system service, admin-enabled)** —
  `dayoos-auto-security.service` is inert by default via
  `ConditionPathExists=/etc/dayoos/auto-security.enabled`. Enabling it
  (Settings tab / `sudo dayo-updates auto-security --enable --yes`)
  creates that marker and enables the daily timer; the service then
  installs **security-classified updates only**, through the same
  transaction path. It is the only automatic-install mechanism — there
  is no competing unattended-upgrades policy.
- **Restart** — never automatic, ever. If dpkg marks
  `reboot-required`, you are notified and decide.

## Rollback & repair

- Before big updates: *Pre-update /etc backup* (Phase 6). Restore via
  Backup Manager.
- Interrupted transaction: `dayo-updates repair`
  (`dpkg --configure -a` + `apt-get -f install`, confirmed + admin).
- Btrfs snapshots: available only when the root filesystem actually is
  Btrfs with tools present (Phase 6 detects and refuses honestly
  otherwise). On ext4 installs there is no filesystem rollback and the
  Update Center says so instead of promising one.

## CLI quick reference

```
dayo-updates overview | check [--notify] | security | release
dayo-updates refresh --yes                      # sudo/pkexec (apt-get update)
dayo-updates install-updates [--security-only] [--flatpak] [--package P] --yes
dayo-updates packages [--search TERM] | details --package P
dayo-updates install-package --package P --yes
dayo-updates remove-package --package P --yes   # protected packages refused
dayo-updates maintenance | clean-cache --yes | clean-orphans --yes | repair --yes
dayo-updates preupdate-backup [--dest DIR] --yes
dayo-updates runtimes | upgrade-wine --yes
dayo-updates transactions | retry --index N --yes
dayo-updates reboot-required | rollback-info
dayo-updates settings [--set KEY=VALUE ...]
dayo-updates enable-auto-check --yes | disable-auto-check --yes
sudo dayo-updates auto-security --enable --yes  # or --disable
```

## Known limitations (v1)

- Verification: 20 unit tests (stub apt/dpkg/flatpak/notify/systemd)
  + CLI smoke on the dev container. Real installs, scheduler timers
  firing, and reboot-required flows need a VM/host run — no Phase 11
  capability claim rests on container evidence.
- CVE-level detail is the distribution tracker's domain; Dayo shows
  the authoritative source archive per security package and links
  nothing it cannot verify.
- Pre-update backup covers `/etc` configuration (Phase 6 system
  scope); full-system rollback exists only on Btrfs installs via
  Phase 6 snapshots.
- AppImage updates remain manual (no update channel exists for
  AppImages in the compat engine); they appear in package views only
  through the App Center where integrated.
