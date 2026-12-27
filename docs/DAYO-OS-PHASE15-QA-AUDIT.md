# Dayo OS Phase 15 — Complete system audit (QA)

Date: 2026-12-27. Method: code inspection of every package, the
build/boot/installer pipeline, and cross-component reference
audits (now encoded as `tools/tests/test_system_integration.py`).
Verdicts: **Implemented** (code + unit tests), **Partial**,
**Missing**, **Broken**, **Duplicated**, with security/integration
notes. "Implemented" here never means "run on a real Dayo boot" —
no ISO has booted yet (see Critical findings in the QA report).

## Per-component findings

| Component | Implemented | Partial / Missing | Duplicated / Integration notes |
|---|---|---|---|
| Kernel/config (dayoos-base) | Meta-package: kernel, dracut, grub, firmware-linux-free, NetworkManager, sudo, locales | Kernel choice is distro default; no custom kernel config | grub-pc \| grub-efi-arm64 alternatives look inconsistent per-arch — verify at first arm64 boot |
| Desktop (dayoos-desktop, KDE Plasma/SDDM) | plasma-desktop, sddm, konsole, dolphin, firefox-esr, plasma-nm/pa, breeze | No shipped KDE defaults beyond branding wallpaper (Phase 12); Theme Studio/wallpaper tooling is the frozen browser prototype, **not** native | Desktop runtime never executed (no ISO boot) |
| Bootloader/ISO (build/) | debootstrap→squashfs→xorriso hybrid, signed shim pool, EFI img + El Torito, GRUB theme + serial entry, manifest + verify (Phase 12) | arm64 path experimental; Secure Boot chain unverified | verify-iso.py + boot-test.sh harnesses ready for host |
| Installer (Phase 10) | Safety layer over Calamares; unpackfs fix; ext4/btrfs only; preflight/plan/verify; LUKS via Calamares option (guidance only in Security Center) | Real install never run; encryption-at-install untested | **Phase 15 fix:** added missing polkit policy for consistency |
| Backup (Phase 6) | rsync/Borg engines, timers, recovery entry, config backups reused by Updates/Performance/Security | Borg/rsync absent in sandbox (unverified execution) | Shared by 3 later phases — single implementation ✓ |
| Compat (Phase 7) | Honest Wine/Proton/Waydroid/Darling detection, never auto-modifies runtimes | No runtime present in sandbox to exercise flows | Consumed by App Center + Security ✓ |
| App Center (Phase 8) | Real apt/Flatpak engine; HTTPS-gated repos; history; locks | GUI never rendered; no live transactions yet | Transactions reused by Update Center ✓ |
| Devices (Phase 9) | sysfs-first inventory, Driver Center via App Center, sensors | lm-sensors binaries absent in sandbox; SMART unverified | Static info reused by Performance/Security ✓ |
| Updates (Phase 11) | Archive-classified security updates, dedup notifications, timers, auto-security marker-gated | apt execution unverified end-to-end | Consumed by Security Center ✓ |
| Performance (Phase 13) | Live /proc+/sys rates, boot analysis, profiles, protected services, benchmarks | No Dayo boot numbers yet | Reuses Devices + Backup ✓ |
| Security (Phase 14) | nftables w/ rollback, ClamAV scan/quarantine, Flatpak perms, integrity, assessment (no score) | Real enforcement unverified (binaries absent) | Reuses Updates/AppCenter/Backup/Compat ✓ |
| Privacy (in Security) | Mic mute (PipeWire), telemetry/geoclue status (both absent by default) | Camera/location toggles honestly not offered | Portal data via Flatpak inventory ✓ |
| Notifications | libnotify dedup (Updates), security notify-check timer (opt-in) | No central Notification Center daemon exists — KDE's own notification system is the tray; Dayo tools notify through it | Consistent pattern, no duplicates |
| Settings/launcher | KDE System Settings (stock) + 8 Dayo .desktop entries, all Exec/Icon verified Phase 15 | No Dayo Settings app (by design — KDE's is used); Theme Studio native version missing (browser prototype only) | Launcher completeness test-encoded |
| Browser prototype (dayo-os/) | Frozen reference (Phases 1–5) | Not in ISO, not maintained | Kept untouched per standing instruction |

## Security sweep results (Phase 15, §8)

- No hardcoded credentials/secrets in shipped code (grep + test).
- No `shell=True`, `os.system`, `eval`, `exec(`, `pickle` in
  native engines/CLIs/GUIs (test-encoded; Qt `app.exec()` is the
  only look-alike).
- All privileged paths go through pkexec/polkit with
  confirm-first APIs; installer gained its missing polkit policy
  this phase (consistency fix).
- Temp files: mkstemp 0600 for firewall handoff; quarantine
  hashes recorded; `/etc/shadow` never opened (canary-tested).
- Docs guidance fixed: INSTALL.md no longer suggests disabling
  Secure Boot; "both boot modes work" overclaim removed.
- Remaining accepted risks are documented limitations, not code
  defects (no scoring, no per-app firewall rules, on-demand AV).

## Duplication assessment

Internal `_run`/formatter helpers repeat across engines
(standalone-package design; changing this now risks regressions
for cosmetic gain — classified Low/Informational). Logic-level
duplication was *not* found: later phases delegate (transactions
→ App Center, static hardware → Devices, backups → Backup,
update classification → Updates, runtime status → Compat).

## Integration problems found & fixed in Phase 15

1. Installer lacked a polkit policy (all other privileged Dayo
   tools ship one) → added `org.dayoos.installer.policy` + wired
   into debian/install.
2. INSTALL.md advised disabling Secure Boot and claimed both
   boot modes "work" → corrected to verified-status language.
3. No cross-component regression tests existed → added
   `tools/tests/test_system_integration.py` (18 tests).

No other code defects were found by the audit greps: lists↔dirs
match on both distros, all desktop Exec/Icon resolve, all
polkit XML valid, all debian/install sources exist, all systemd
ExecStart targets shipped, binary names unique, docs links
resolve, all 8 engines import together with zero missing
cross-API symbols, hooks syntax-clean.
