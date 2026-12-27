# Dayo OS Phase 11 — Updates Audit (pre-implementation inspection)

Date: 2026-12-27 · Base: `main` @ PR #6 merge `6b146a5`.

## Verified platform facts

- **Base/package manager:** Debian 13 "trixie" (Ubuntu 26.04 spike),
  `apt`/`dpkg`. No `unattended-upgrades` and no `libnotify-bin` in either
  package list (Phase 11 adds `libnotify-bin`; unattended-upgrades is
  deliberately *not* added — see Scheduler decision below).
- **Phase 8 App Center already provides** (reused, not duplicated):
  `apt_updates()` / `all_updates()` (apt + Flatpak), `apt_install`,
  `apt_remove`, `apt_upgrade(name=None)` transactions with confirm +
  admin + one-at-a-time lock + JSONL history, `flatpak_update/repair`,
  `apt_search`/`apt_show`, repository list/toggle/add/remove
  (HTTPS-gated, Dayo-managed files), `read_history()`.
- **Phase 7 compat provides** `all_statuses()` (linux/windows/android/
  macos detection incl. versions), `flatpak_updates()`,
  `runtime_updates()` (Wine apt candidate; Waydroid repo note; Proton
  user-managed note), Wine prefix repair.
- **Phase 6 backup provides** `create_backup(..., backup_type="config",
  scope="system")` (system scope refuses unprivileged runs honestly),
  plus Btrfs snapshot helpers (`btrfs_snapshot_status`,
  `create_btrfs_snapshot`, `list_btrfs_snapshots`) that already refuse
  when the root filesystem is not Btrfs.
- **Security classification (real mechanism):** `apt-cache policy <pkg>`
  version table ties the candidate version to origin archives;
  security updates are those whose candidate stanza carries a
  `*-security` archive (Debian `security.debian.org/debian-security`,
  Ubuntu `*-security` suites). The suite from `apt list --upgradable`
  (`trixie-security`, `resolute-security`) is a fast path; policy is
  the authority. Source archive is shown per package.
- **Restart signalling:** Debian convention `/var/run/reboot-required`
  (+ `.pkgs`) written by packages via dpkg triggers — read, never faked.
- **Package-db health:** `dpkg --audit` lists unpacked/unconfigured
  packages; repair path is `dpkg --configure -a` + `apt-get -f install`
  (root + confirmed), never hand-editing the dpkg database.
- **Orphan detection without deleting:** `apt-get -s autoremove`
  simulation output (`Remv` lines) — listing is unprivileged; removal
  is a separate confirmed transaction.

## Scheduler decision (recorded)

Automatic *checking* ships as a per-user systemd timer (unprivileged,
notifies via the settings-gated engine). Automatic *security installs*
ship as a system timer+service that stays inert until an administrator
creates `/etc/dayoos/auto-security.enabled` (GUI/CLI via pkexec) — the
service then upgrades only security-classified packages through the
same confirmed transaction code path. No auto-restart ever: restarts
are detected (`reboot-required`) and notified only. `unattended-upgrades`
was rejected to avoid two competing automatic-upgrade policies on one
system.

## Channels decision (recorded)

Only the distribution's configured archives exist on a Dayo system, so
the only advertised channel is **Stable** (the configured suites).
Testing/Development are reported as "not configured" until matching
repositories are actually added through the validated repository
workflow. No fake channels.

## Rollback decision (recorded)

ext4 default installs have no filesystem snapshots; rollback therefore
means (a) pre-update *config* backup via Phase 6 (`/etc` scope=system,
root required, honestly refused otherwise), (b) Btrfs snapshots only
when Phase 6's own status says the root is Btrfs with tools present,
(c) restore via Backup Manager. Nothing promises full-system rollback
where the filesystem cannot provide it.
