# Dayo OS Phase 26 Audit — File Management, Storage & Data Center

## 1. Actual stack (repo-verified)

- Debian 13 trixie primary (+ resolute candidate list);
  KDE Plasma desktop; Qt6/PyQt6 native apps (house).
- **Dolphin already ships** in both ISO lists (the KDE
  file manager). Phase 26 therefore adds **Dayo File
  Manager + Storage Center** as complementary Dayo-native
  tools (real ops engine shared with other Dayo tools),
  without removing/replacing Dolphin or fighting its
  KIO/trash behaviour: Dayo trash follows the freedesktop
  Trash spec Dolphin also uses.
- ISO storage tools present: parted, dosfstools,
  btrfs-progs, e2fsprogs, smartmontools, unzip, 7zip;
  mount/umount/df/lsblk/tar from base. NOT explicit:
  udisks2, gvfs, exfatprogs, ntfs-3g, f2fs-tools,
  xfsprogs, baloo/tracker, rclone — Phase 26 detects
  them, suggests via App Center (debian Suggests), and
  never claims support from list membership alone.
- Existing engines reused by delegation, never forked:
  Backup (Phase 6/19: borg/rsync engine, manifests,
  restore) for backup visibility; Maintenance storage
  (Phase 19: SMART/TRIM/repair guidance) and Device
  Manager (lsblk/mounts) concepts; Installer/Calamares
  owns partitioning at install time (Phase 10) — Phase 26
  never repartitions the system disk casually.
- No competing mount/index services are introduced:
  no autodiscovery daemon, indexing is opt-in SQLite in
  per-user data (Baloo already ships with KDE for
  Dolphin; Dayo search does not duplicate its index).

## 2. Sandbox reality

Present and live-testable in temp dirs: full file ops
(copy/move/rename/trash/restore), walker search +
content search, SQLite index, statvfs volumes, lsblk
JSON (vda), /proc/mounts, tar/zip archives (stdlib),
preview parsers, chmod perms, duplicate hashing.
Absent: udisksctl, parted/fdisk/mkfs/fsck/blkid,
smartctl/nvme, gio/xdg-open, getfacl, 7z/zstd binaries,
KDE/display. → disk destructive ops are guard+builder
tested with fake runners; SMART/mount/format/fsck live
paths are IMPLEMENTED BUT NOT HARDWARE-TESTED or
BLOCKED honestly. No destructive tests anywhere.

## 3. Decisions

- One package `dayoos-files` (`dayo_files` engine):
  ops, search (walk + opt-in SQLite index; sensitive
  dirs excluded by default; indexing off until enabled),
  storage (volumes/devices/analyzer/duplicates), cleanup
  (preview-only candidates, per-item confirm, never
  personal docs automatically), disks (udisksctl when
  present; format/fsck guarded plans; system-disk and
  mounted-target refusals), archives (stdlib zip/tar;
  traversal-proof extraction; 7z/zstd when tools exist),
  preview (safe stdlib parsers, capped reads), perms
  (chmod real; chown plan-only; critical-path refusal),
  netstore (credential-free saved locations; mounts via
  system tools when present), backup visibility (Phase 6
  manifests, never "valid" without complete status),
  engine + AI intents.
- Two GUIs: `dayo-file-manager`, `dayo-storage-center`
  (+ shared `dayo-files` CLI). Dolphin stays default.
- ISO: package in both lists + build.sh regex + SBOM +
  Phase 16 count test. No index daemon at boot.
