# DAYO OS — Phase 6 Completion Report

**Phase:** Native Backup & Recovery System
**Date:** 2026-12-27
**Direction applied:** Dayo OS is a real operating system distributed as a
bootable ISO. Phase 6 therefore targets the **native ISO track** (Debian 13
“KDE Plasma” distribution), not the browser Web OS track from Phases 1–5,
which is preserved untouched.

## Confirmed OS base (inspected before implementing)

| Aspect | Reality in this repo |
|---|---|
| Distribution | Debian 13 (Trixie), `debootstrap --variant=minbase`, suite `trixie` (`build/build.sh`) |
| Desktop | KDE Plasma (`plasma-desktop`, `sddm`, Dolphin, Konsole…) via `build/packages.list` + `dayoos-desktop` meta-package |
| Installer | Calamares (`dayoos-live`), `live-boot`/`live-config`, live user `liveuser` (hook `10-locale.sh`) |
| Boot | GRUB + Debian signed shim (UEFI Secure Boot), El Torito legacy BIOS on amd64, dracut initrd (`build/iso/grub.cfg`, `make-iso.sh`, `build/build.sh`) |
| Image | Hybrid ISO (xorriso), zstd level-19 squashfs, `LiveOS/squashfs.img` + `LiveOS/reset.sha256` |
| Builder | Docker builder container (`build/Dockerfile`, `build-iso.sh`); arches amd64 + arm64 |
| Packages | Debian meta-packages under `packages/dayoos-{base,desktop,live}` (debhelper 13), flat `build/packages.list` |
| Already shipped relevant tools | `rsync`, `squashfs-tools`, `e2fsprogs` (via minbase), `7zip`; **no** borg/restic/timeshift/snapper/btrfs-progs before this phase |

No native backup code existed before Phase 6; the only pre-existing backup
artefacts were the ISO payload checksums in `make-iso.sh`.

---

## 1. Native Backup Manager features implemented

A reusable engine package (`dayo_backup`) plus three front-ends that all
share it — CLI, Qt GUI, systemd service, recovery console:

- Create / list / verify / restore / delete backups (**Dayo Backup Manager**
  GUI with Dashboard, Create, History & verify, Restore, Schedule, Storage,
  Recovery tabs; `dayo-backup` CLI with the same verbs).
- Destination picker + free-space reporting from `statvfs` (never invented).
- Real progress (bytes copied / % from the copy backend; parsed rsync
  progress2 when rsync runs) and a working **Cancel** (engine cancellation
  event → subprocess terminated → partial data quarantined as incomplete).
- Per-file SHA-256 manifest per backup; `verify` recomputes and names
  missing/changed/corrupt files.
- Backup history with type/engine/file-count/size; retention preview listing
  exactly what would be removed before any deletion.
- Scheduling UI + CLI (profiles, frequency, time, enable/disable, last/next).
- Storage page from real `lsblk` + `df` output.
- Encrypted (Borg) create/list/check/restore/export-recovery-key flows.
- Btrfs snapshot status/create/list/delete (admin-gated, detection-gated).
- Error reporting with recovery instructions (CLI exit types, GUI dialogs,
  recovery-console messages). No simulated/simulated-progress paths exist.

## 2. Backup technologies selected (evaluated, then chosen)

| Candidate | Decision | Why |
|---|---|---|
| **rsync** | ✅ Primary plain-copy engine | Already in `packages.list`; incremental-capable, preserves modes/symlinks, selective restore is trivial, works on any filesystem, can target mounted network shares / SSH paths |
| **Internal Python copy backend** | ✅ Fallback | Used automatically when no rsync binary exists (and explicit `--engine copy`); preserves mode/mtime/symlinks, reports errors per file, cancellable. This is what the sandbox tests exercised for real |
| **BorgBackup** | ✅ Encrypted/deduplicated snapshots | Mature Debian package; Borg provides authenticated encryption (`repokey-blake2`), compression, dedup, `check`/`--verify-data`; works on any local filesystem |
| **Btrfs snapshots** | ✅ Only where real | Atomic read-only root snapshots via `btrfs-progs`, **only** when `findmnt` reports the root is actually Btrfs; otherwise honestly unavailable |
| Restic | ❌ Not selected | Capable, but duplicating Borg’s role for no Dayo-specific gain; one encrypted engine keeps the image and docs simpler |
| Timeshift / Snapper | ❌ Not selected | Both wrap rsync/Btrfs with their own layouts/daemons and assume layouts Dayo’s installer does not currently guarantee; Btrfs snapshot functions + Borg/rsync cover the need without two more privileged tools |
| Blind live-root copy for “full system” | ❌ Rejected | Copying a running rootfs mid-change yields unreliable images; Btrfs snapshots (atomic) or personal+config backups are the supported alternatives |

## 3. Supported backup types

- **Personal File Backup** — user-selected files/folders; defaults Desktop,
  Documents, Downloads, Pictures, Videos, Music (existing ones only).
- **User Configuration Backup** — `~/.config/dayoos`, `kdeglobals`,
  `plasmarc`, `plasma*` (KDE user settings).
- **System Configuration Backup** — `/etc/dayoos`, hostname/hosts/fstab,
  NetworkManager system-connections. **Administrator only**; unprivileged
  runs are refused with instructions instead of capturing a partial copy.
  Destination dirs for config backups are `chmod 700`.
- **Encrypted Borg Archive** — any of the above sources into a Borg repo.
- **Btrfs snapshot** (full-`/`) — only on Btrfs roots (see §7).

Personal vs configuration vs snapshot data are stored separately and labelled
by `type`/`scope` in every manifest.

## 4. Supported filesystems & destinations

Any mounted writable filesystem that POSIX copy/rsync/Borg can write:
internal drives, USB drives, secondary partitions, mounted NFS/SMB/SFTP
shares, loop-mounted images. Availability/space is always read from the
kernel (`statvfs`, `lsblk -J`, `df -P`, `findmnt`). Btrfs snapshots
additionally require root-on-Btrfs. Unsupported situations (ext4 root +
snapshot request, missing binary) produce explicit “unavailable” results.

## 5. Scheduling implementation

- `dayo-backup.timer`: `OnCalendar=*-*-* 02:00:00`, `Persistent=true`,
  randomised delay 15 min → `dayo-backup.service`
  (`ExecStart=dayo-backup schedule run-due --system`, runs as root, journal
  logging). No desktop session needed; missed 02:00 runs execute at next boot.
- Profiles (JSON): `~/.config/dayoos/backup.json` (user) or
  `/etc/dayoos/backup.json` (system). Frequencies: **manual, daily, weekly**
  (weekday-aware), **monthly** (calendar months, clamped), **custom**
  (interval days), each with an `HH:MM` time. The service wakes daily and
  runs only due profiles; state (last attempt/success/error/next run) lives in
  the state JSON and is shown by `dayo-backup status` / the GUI.
- Retention per profile runs after a successful scheduled backup
  (keep_last/daily/weekly/monthly/minimum + optional `max_total_bytes`;
  never deletes the only remaining valid backup).

## 6. Restore functionality

- Browse backups (`list`), preview contents (manifest file list; GUI file
  checklist; recovery console listing), select files/directories (absolute
  source paths, stored paths, or directory prefixes; `..` traversal refused).
- Pre-restore: space check, **integrity verification by default**
  (`--skip-verify` is an explicit, warned opt-out), conflict detection.
- Conflicts never silently overwrite: interactive choice
  (overwrite/skip/abort), or explicit `--overwrite` / `--skip-conflicts`.
  Overwrites first copy the current files to
  `<target>/.dayo-safety-<timestamp>/`.
- Restoring to `/` reproduces original locations; restoring to a folder
  reproduces the same paths beneath it. Borg restores extract to a staging
  area, then pass through the same conflict/safety machinery.
- Incomplete/failed backups are refused as restore sources.

## 7. Recovery environment implementation

- New GRUB entry **“Dayo OS recovery tools”** boots the same live image with
  `dayoos.mode=recovery`.
- `dayo-recovery.service` is gated on that kernel flag
  (`ConditionKernelCommandLine=`), conflicts with `display-manager`/`sddm`,
  and runs `/usr/lib/dayoos/dayo-recovery` — a curses console on tty1 that
  needs no KDE session: start normal system, restore (verify-first,
  conflict-aware), inspect storage (`lsblk`/`df`), read-only `fsck -n`,
  UEFI boot-entry repair, status/logs (`journalctl -u dayo-backup`), reboot/
  shutdown.
- Boot-entry repair is validation-first: the target must be a `/dev/...`
  disk whose partition `blkid`-reports `vfat`, the user must type-confirm the
  exact disk+partition, and only then is `efibootmgr` invoked (arch-aware
  loader path, replaces an existing “Dayo OS” entry). Nothing is written on
  any validation failure.

## 8. Security & integrity measures

- Per-backup `MANIFEST.json` (schema v1): id, timestamps, host, type/scope,
  engine, encrypted flag, sources, per-file path/type/size/SHA-256/mtime/mode,
  stored bytes, errors. Written atomically (`tmp` + fsync + rename).
- Atomic publication: work in `.incomplete-<id>`, rename to `<id>` only on
  full success; interrupted/cancelled runs remain `.failed-<id>` with an
  explicit incomplete manifest and are excluded from valid listings/restores.
- Per-destination `flock` prevents concurrent writers.
- Pre-flight space checks (source size estimate vs `statvfs` free space,
  2% margin) for both backup and restore.
- Symlinks are recreated as symlinks (never followed); destination-inside-
  source recursion is refused.
- Encryption: Borg’s own authenticated encryption only. Passphrase comes from
  the environment or an interactive no-echo prompt, passes to Borg via its
  environment, and is **never stored or logged by Dayo**. Recovery-key export
  writes `0600` and instructs separate storage; UI/CLI/docs warn that losing
  passphrase + key = losing the backups. Unencrypted backups are labelled
  unencrypted everywhere.
- System-scope operations require root (engine checks) and are authorised
  through polkit (`org.dayoos.backup.manage`, `auth_admin_keep`) — launch
  system operations with `pkexec dayo-backup ...`.
- No custom cryptography was introduced.

## 9. Files created and modified

**Created**

| File | Purpose |
|---|---|
| `packages/dayoos-backup/usr/lib/python3/dist-packages/dayo_backup/engine.py` | Core engine: copy/rsync backends, manifests, verify, restore, retention, storage, scheduling, Btrfs |
| `…/dayo_backup/borg_engine.py` | Borg adapter (encrypted archives, check, extract, key export) |
| `…/dayo_backup/__init__.py` | Package exports |
| `packages/dayoos-backup/usr/bin/dayo-backup` | CLI (create/list/verify/restore/delete/prune/schedule/storage/status/snapshot/export-key) |
| `packages/dayoos-backup/usr/bin/dayo-backup-manager` | Native Qt/KDE Backup Manager GUI |
| `packages/dayoos-backup/usr/lib/dayoos/dayo-recovery` | Recovery-environment console (tty1, curses) |
| `…/usr/lib/systemd/system/dayo-backup.service` / `.timer` | Scheduler service + daily persistent timer |
| `…/usr/lib/systemd/system/dayo-recovery.service` | Recovery console service (cmdline-gated) |
| `…/usr/share/polkit-1/actions/org.dayoos.backup.policy` | Admin authorisation policy |
| `…/usr/share/applications/dayo-backup-manager.desktop` | App-menu entry |
| `…/usr/share/kio/servicemenus/dayo-backup.desktop` | Dolphin “Back up with Dayo Backup…” action |
| `…/usr/share/icons/hicolor/scalable/apps/dayoos-backup.svg` | Original Dayo backup icon (Midnight/Electric palette) |
| `packages/dayoos-backup/etc/dayoos/backup.json` | Example system profile |
| `packages/dayoos-backup/debian/{control,changelog,compat,rules,install}` | Debian package definition |
| `packages/dayoos-backup/tests/test_backup_engine.py` | 25 unit/integration tests |
| `build/hooks/60-backup.sh` | Build hook: enable timer/recovery units, state dirs, byte-compile |
| `docs/BACKUP.md` | User/admin guide (also shipped in the package) |
| `docs/DAYO-OS-PHASE6-REPORT.md` | This report |

**Modified**

| File | Change |
|---|---|
| `build/packages.list` | Install local `dayoos-backup` package |
| `build/build.sh` | Exclude `dayoos-backup` from remote apt line (installed from local `.deb`, like other meta-packages) |
| `build/iso/grub.cfg` | “Dayo OS recovery tools” entry (`dayoos.mode=recovery`) + docs |
| `tools/verify-iso.sh` | Reports whether the backup payload is inside `squashfs.img` when xorriso/unsquashfs are available |
| `.github/workflows/build-iso.yml` | New `backup-tests` job (installs rsync+borgbackup, runs the unit suite) |
| `README.md` | Feature bullet |

## 10. Dependencies added

**ISO/image-level (via the `dayoos-backup` package `Depends:`):**
`borgbackup`, `btrfs-progs`, `polkitd`, `python3-pyqt6`, plus `rsync`
(already shipped), `util-linux`, `e2fsprogs`, `python3 ≥ 3.11`.
No pip/npm/Node dependencies; the engine is Python-stdlib-only apart from the
external `borg`/`rsync`/`btrfs` binaries it drives. Borg + btrfs-progs +
PyQt bindings are the image-size cost; PyQt6 reuses the Qt6 stack already
pulled in by KDE Plasma.

## 11. ISO build changes

- `dayoos-backup` is built by the existing local-meta-package mechanism in
  `build/build.sh` (debhelper in the builder container) and installed into
  the rootfs from `dayoos-debs/`; its `Depends:` pull Borg etc. from Debian.
- Hook `60-backup.sh` enables `dayo-backup.timer` + `dayo-recovery.service`
  (offline enable in chroot) and creates `/var/lib/dayoos-backup` (`0700`).
- GRUB gains the recovery entry; `tools/verify-iso.sh` can now confirm the
  payload landed in the squashfs.
- Existing entries/behaviour (Try/Install/Safe graphics, shim Secure Boot,
  BIOS El Torito) are unchanged.

## 12. Tests performed and results

| Test | Result |
|---|---|
| Unit/integration suite (`python3 -m unittest discover -s packages/dayoos-backup/tests`) | ✅ **25 tests OK** — create+manifest hashes, verify OK, byte-flip corruption detected & restore refused, restore all/selection/traversal guard, conflict skip + overwrite-with-safety, cancel → never complete, unreadable-file failure, destination lock, insufficient-space refusal, delete-last-valid refusal, retention plan/prune + only-valid protection, daily/weekly/monthly/custom/manual next-run & due logic, `run_due_profiles` end-to-end, real `df` storage info, honest Borg/Btrfs unavailability, rsync command+progress parsing, **rsync backend via stub binary**, **Borg adapter via stub binary** (init/create/list/check/extract/key-export 0600) |
| CLI end-to-end (sandbox) | ✅ create → list → verify → restore round-trip; schedule set → run-due (success) → run-due (not-due, next-run shown) → status → prune dry-run → storage with destination check |
| Python syntax (`py_compile` engine/CLI/GUI/recovery/tests) | ✅ Pass |
| Shell syntax (`bash -n` hook/build/verify scripts) | ✅ Pass |
| systemd unit parse (`systemd-analyze verify`) | ✅ Exit 0 (only expected “binary not installed in sandbox” notices); `systemd-analyze calendar` validates the timer expression |
| Debian `install` targets exist for every payload path | ✅ 13/13 |
| GitHub `backup-tests` CI job | ⏳ Defined; not run here (owner’s GitHub Actions are disabled — known from Phases 1–5) |

**Not run in this sandbox** (no Docker, no rsync/borg/btrfs binaries, no
display/PyQt6, no systemd PID 1, no QEMU): real-rsync and real-Borg binary
execution, GUI interaction, timer firing after reboot, ISO build, VM boot.
The rsync/Borg *Dayo-side* orchestration is stub-tested; the system-side
behaviour is not claimed as tested.

## 13. Virtual machine boot test results

**Not performed — and therefore not claimed.** This sandbox has no Docker or
QEMU (`build-iso.sh` requires Docker), so no ISO was built and no boot test
was possible here. The ISO changes follow the existing, previously reviewed
build workflow exactly (local `.deb` + hook + GRUB entry), the CI workflow
already builds ISOs on push/PR (once Actions are re-enabled), and
`tools/verify-iso.sh` now checks for the backup payload inside the image.
Building the ISO and booting it (live session, installed session, recovery
entry, Backup Manager launch, scheduled run across a reboot) is required
follow-up on a Docker/QEMU-capable machine before anyone calls this image
boot-tested.

## 14. Known limitations

- **Recovery-entry boot, GUI click-through, real Borg/rsync binaries, timer
  firing and reboot persistence** are implemented but unverified end-to-end
  (see §12–13). Treat the native artefacts as “code-complete, VM-verification
  pending”, not as field-tested.
- **Full-system backup on non-Btrfs** is unsupported by design (no snapshot
  primitive to do it atomically); personal + configuration backups are the
  supported path there.
- **Calamares installer defaults** are not in this repo (no installer config
  ships here), so Dayo cannot guarantee the installed root filesystem type;
  Btrfs capability is detected at runtime and reported honestly either way.
- **Scheduler granularity:** the timer wakes daily at 02:00; custom
  frequencies are evaluated at that daily tick (a “every 3 days” profile can
  therefore run up to ~a day after its exact hour on its due date).
- **Manifest hashing cost:** SHA-256 per file is computed at backup time
  (integrity guarantee) — large media libraries will hash-bound the run.
  `--no-hash` exists but voids verification and is labelled as such.
- **Network destinations** rely on the share being mounted (standard for
  rsync/copy) or Borg’s SSH transport; Dayo does not mount SMB/NFS itself.
- **No in-GUI system-scope operations by elevation prompt:** system config
  backups/schedule edits are CLI + `pkexec` (polkit policy supplied); the GUI
  handles user-scope work and explains the admin path.
- ISO size grows by Borg/Btrfs/PyQt-binding packages; not measured until an
  ISO is actually built.

## 15. Remaining work

1. Build the ISO on a Docker host (`./build-iso.sh`), run
   `tools/verify-iso.sh`, boot live + installed sessions in QEMU; launch
   Backup Manager; run create/verify/restore in the GUI.
2. Boot the **recovery entry**; restore from the recovery console onto a
   wiped test disk; exercise `fsck -n` and (on a disposable VM disk) the UEFI
   repair path.
3. Re-run the unit suite plus a real-Borg round-trip (the new CI job installs
   `borgbackup`; add/extend a Borg integration test there once Actions run).
4. Test a scheduled backup across a VM reboot (timer `Persistent=true`), and
   an external-USB destination on real hardware.
5. Decide the installer’s default filesystem (add Calamares config to the
   repo if Btrfs-by-default snapshots are desired) — only then can Btrfs
   snapshots be promised rather than detected.
6. Re-enable GitHub Actions for the account so ISO + backup-tests CI execute.

---

## Feature classification

| Feature | Classification |
|---|---|
| Personal file backup (internal copy backend) | ✅ Fully implemented and tested |
| Personal file backup (rsync backend) | ⚠️ Partially implemented — command/progress/stub-tested; real rsync binary unavailable in sandbox (ships in ISO) |
| User configuration backup | ✅ Fully implemented and tested |
| System configuration backup | 🔐 Requires administrator privileges (implemented + polkit; refusal path tested) |
| Encrypted Borg backup/check/restore/key-export | ⚠️ Partially implemented — adapter stub-tested end-to-end; real Borg unavailable here |
| SHA-256 manifest + integrity verification + corruption detection | ✅ Fully implemented and tested |
| Selective restore (files/dirs, preview, traversal guard) | ✅ Fully implemented and tested |
| Conflict handling + safety copies before overwrite | ✅ Fully implemented and tested |
| Interrupted/cancelled backup handling (incomplete quarantine) | ✅ Fully implemented and tested |
| Destination lock, space checks, permission-failure handling | ✅ Fully implemented and tested |
| Retention policy + prune preview/apply (never delete last valid) | ✅ Fully implemented and tested |
| Storage inspection (lsblk/df/statvfs, real values) | ✅ Fully implemented and tested |
| Scheduler logic (daily/weekly/monthly/custom/manual, due/next, state) | ✅ Fully implemented and tested |
| systemd timer firing, incl. after reboot | ⚠️ Partially implemented — units parse-verified, `run-due` logic tested; PID-1 firing untestable in sandbox |
| External USB / network destinations | 🔌 Requires additional hardware — generic mounted-path support tested; physical USB/network mounts unverified |
| Btrfs full-system snapshots | ⚠️ Partially implemented — detection + admin-gated create/list/delete implemented; sandbox root is not Btrfs so creation untested |
| Full-system copy backup on non-Btrfs | 🚫 Unsupported by current architecture (by design; alternatives documented) |
| Recovery environment (GRUB entry + console service) | ⚠️ Partially implemented — entry/service/console implemented; boot test pending (no Docker/QEMU here) |
| UEFI boot-entry repair | ⚠️ Partially implemented — validation + confirm + `efibootmgr` implemented; untested on real firmware |
| Native Backup Manager GUI | ⚠️ Partially implemented — code complete & syntax-checked; no PyQt6/display in sandbox to run it |
| ISO build with backup payload | ⚠️ Partially implemented — build/hook/GRUB changes complete; ISO not built in this environment |
| VM boot verification | ❌ Not implemented (environment limitation, explicitly not claimed) |

Phase 6 stops here. Phase 7 will not begin without approval.
