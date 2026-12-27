# Dayo OS Phase 14 — Advanced Security, Firewall & Privacy Center: Report

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos` · New package:
`packages/dayoos-security` (Dayo Security Center) · Audit:
`docs/DAYO-OS-PHASE14-SECURITY-AUDIT.md` · Guide:
`docs/SECURITY-CENTER.md`

Note: the frozen browser prototype's simulated "Security Center"
(Phase 5) is untouched reference material; this phase ships the
native, real-mechanism center.

## 1. Security features implemented

Transparent assessment dashboard (10 controls, evidence-based
states: enabled/disabled/unsupported/unknown/degraded/warning/
attention — **no numeric score**, by documented design); nftables
firewall management; ClamAV on-demand scanning + quarantine;
Flatpak permission inventory + enforceable network revoke;
privacy status + real mic-mute control; listening-port/DNS/
connection visibility; hash-free account/login reporting; LUKS
detection + guidance; Secure Boot/module-signing/repo-trust/file-
mode integrity; redacted centralized logs; Phase 11 security-
update integration; deduped change notifications; Phase 6
security-config backup. Every mutation is confirm-gated,
pkexec/polkit-authorized where privileged, recorded, and
reversible where the mechanism allows.

## 2. Firewall technology used

**nftables only** (no ufw/firewalld stacking conflicts). Desired
config (policies + rules: direction, protocol, port/range,
source CIDR v4/v6, interface) renders deterministically to one
`inet dayo_filter` table; ISO default is inbound drop (loopback +
established/related allowed), outbound accept, forward drop
(hook 98 installs it over the stock flush template and enables
the unit). Apply flow: lockout-risk analysis → explicit
acknowledgement for risky configs → previous `/etc/nftables.conf`
recorded → `nft -c` syntax check → apply → service enable, all
via a pkexec'd internal subcommand; failures roll the file back.
**Restore previous config** is a first-class action. Per-app
egress rules are honestly not offered (nftables can't attribute
connections to binaries reliably).

## 3. Malware detection integration

ClamAV on-demand (`clamscan -r`/`clamdscan` when installed):
manual file/folder scans, real output parsing
(`path: Virus FOUND` — a parser bug here was caught by tests),
signature DB freshness from database mtimes, history recording.
Quarantine moves files with SHA-256 metadata behind confirmation;
restore never overwrites; permanent removal is a separate
explicit action. **No real-time protection is claimed** (no such
service is implemented), and the UI states that scanning does
not guarantee complete protection. FreshClam is packaged but
its service is **not auto-enabled** (hook 98 documents this).

## 4. Application isolation mechanisms

Flatpak inventory from `flatpak info --show-permissions`
(network/sockets/devices/context), sandboxed via bubblewrap;
network revoke/restore via real `flatpak override`
(`--noshare=network`/`--share=network`). AppArmor status from
sysfs/aa-status; SELinux reported unsupported on Debian (honest).
Compat runtimes (Wine/Waydroid) surfaced via Phase 7 engines,
never modified. Native .deb apps are labelled unsandboxed
unless profiled — no fake toggles anywhere.

## 5. Privacy controls implemented

Enforceable only: microphone runtime mute via
PipeWire/PulseAudio (`pactl`), telemetry presence/status with a
real opt-out (`PARTICIPATE=no`) when popularity-contest is
installed (absent by default), geoclue presence/status, camera
*presence* reporting (explicitly no fake toggle — the OS has no
global camera kill-switch), per-app portal-capability visibility
via Flatpak permissions. Nothing is transmitted anywhere.

## 6. Disk encryption support

Detection: LUKS devices (lsblk), crypttab, root-on-mapper →
state enabled/disabled with plain detail ("NOT encrypted" when
so). Guidance directs to Calamares LUKS install on a verified
backup or cryptsetup for new volumes. The Center never enables
encryption silently, never converts existing installs, and
never stores recovery keys. `cryptsetup` added to ISO lists for
tooling.

## 7. Secure Boot status

Real reads: `mokutil --sb-state` when present, else the EFI
SecureBoot variable byte; absent efivars → `unsupported`
(legacy BIOS/container) rather than a guess. Kernel module
signing (`module_sig_enforce`) + lockdown reported, never
modified. The signed shim chain ships in the ISO (Phases ≤12);
an actual Secure Boot *boot* remains unverified until a host
boot exists — stated plainly, not claimed.

## 8. Vulnerability detection integration

Reuses Phase 11 `dayo_updates.check_updates()`: security
updates classified by source archive (the authority), with
candidate versions and source shown; never name-based guesses.
Installed-version inventory is delegated to Update Center/App
Center rather than duplicated. If the updates engine is absent,
the control reports `unsupported` honestly.

## 9. Security tests and results

**206/206 green** (39 new security tests): nft rendering
(v4/v6/interface/outbound), input validation (ports/CIDR/iface
injection-shaped strings), lockout-warning rules, apply/
rollback/restore against temp files with fake `nft`/`systemctl`
runners (syntax-failure and missing-previous paths included),
ClamAV output parsing + scan wiring + signature staleness,
quarantine round-trips incl. no-overwrite restore, Flatpak
permission parsing + override argv guards, account parsing with
a canary proving `/etc/shadow` content never reaches output,
login/policy/screen-lock/autologin fixtures, LUKS/SecureBoot/
module-signing fixtures (synthetic efivar bytes), `trusted=yes`
scan, stat-only critical modes, world-writable sampling,
`/proc/net` listening-port + process mapping (fake fd symlinks),
DNS stub detection, assessment assembly (asserts no "score"
anywhere), log redaction, notification dedup, CLI smoke.
Hook 98 exercised against a fake rootfs (stock→default,
custom preserved, missing created). Real nft enforcement,
real ClamAV scans (incl. EICAR), and Flatpak overrides are
**host-verification items** (binaries absent here) — not claimed.

## 10. Files created and modified

Created: `packages/dayoos-security/` (engine ~1600 lines, CLI,
GUI, debian/, desktop entry, shield SVG icon, polkit policy,
notify timer units, default nftables ruleset, shipped guide, 39
tests), `build/hooks/98-security-defaults.sh`,
`docs/DAYO-OS-PHASE14-SECURITY-AUDIT.md`,
`docs/SECURITY-CENTER.md`, this report.
Modified: `build/build.sh` (strip regex += security), both
package lists (+dayoos-security, +nftables, +clamav,
+clamav-freshclam, +cryptsetup, +mokutil, +apparmor,
+pulseaudio-utils), CI workflow (security tests), README,
architecture plan.

## 11. Dependencies added

ISO: dayoos-security, nftables, clamav, clamav-freshclam,
cryptsetup, mokutil, apparmor, pulseaudio-utils. Package
Depends additionally: python3-pyqt6, dayoos-updates,
dayoos-backup, dayoos-devices. FreshClam service stays disabled
by default (resource policy, §18).

## 12. ISO integration status

Code-wired end-to-end (meta-package glob, lists, hook 98,
strip regex, CI). No ISO built in this sandbox (Phase 12
Docker/QEMU blocker unchanged), so installed-system persistence
of firewall defaults is hook-verified, not boot-verified.

## 13. Known security limitations

- No real-time AV; on-demand only, signature-dependent.
- Firewall per-app attribution not supported by nftables alone.
- Secure Boot *boot* unverified until host testing.
- `lastb` and journal auth sources need privileges; states
  degrade to unknown/unsupported honestly.
- AppArmor profile *effectiveness* per app is out of scope
  (global status only); SELinux unsupported on Debian.
- Sandbox lacks nft/clam/flatpak/efivars binaries — enforcement
  paths are fake-runner + fixture proven, host pending.

## 14. GitHub branch and commit IDs

Branch `arena/3488905e-dayoos` (platform-fixed). PR #7 merged
(`ef1a3aa`), PR #8 merged (`0ea5e49`), and PR #9 (Phase 13) was
merged at the start of this phase's commit sequence to keep
phase PRs separate (merge commit recorded on GitHub). Phase 14
commit hash is recorded in its PR. No force-push, no release
published.

## 15. Recommended next phase

**Phase 15 candidate: host verification & first-boot hardening**
— build the ISO on a capable host, boot UEFI+BIOS, exercise the
firewall/AV/Secure-Boot paths for real, fix what reality breaks,
and record the project's first end-to-end evidence. Stopped
here for approval.
