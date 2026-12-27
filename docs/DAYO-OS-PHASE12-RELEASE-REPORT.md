# Dayo OS Phase 12 — ISO Generation, Boot Testing & Release Engineering: Report

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos` · Base: Debian 13
(trixie) default, Ubuntu 26.04 (resolute) gated spike · Audit:
`docs/DAYO-OS-PHASE12-BUILD-AUDIT.md`

## Headline honesty statement

**No ISO was generated and no boot/install test was executed in this
sandbox.** The sandbox has no Docker, debootstrap, xorriso, mksquashfs,
or QEMU (verified), and GitHub Actions is disabled account-side. Phase
12 therefore hardened the build pipeline, added tested verification
tooling, and gated release publication — it does **not** claim a
bootable ISO, a successful install, or Secure Boot verification. Those
remain open items for a capable host (see §7).

## 1. ISO path, size, SHA-256, version

- ISO path: none produced here. Build output on a capable host:
  `out/dayoos-<VERSION>-<arch>.iso` (`VERSION` file = `1.0.0`).
- Size/SHA-256: not applicable (no artifact). `build.sh` writes
  `SHA256SUMS` and `release-manifest.json` (size + sha256 + build id)
  on every real build; CI uploads both.
- Version/build id: `build/build.conf` + `VERSION`; build id = git
  short sha via `build-iso.sh` (`DAYO_GIT_SHA`), else UTC date.

## 2. Boot modes and architectures

| Mode | amd64 | arm64 |
|---|---|---|
| UEFI (signed Debian shim, GPT hybrid) | Built by pipeline; **boot unverified** | Experimental; unverified |
| Legacy BIOS (El Torito) | Built by pipeline; **boot unverified** | n/a |
| USB flash | Hybrid image; unverified | Experimental |
| VM (QEMU/KVM) | Harness ready; **not run** | Experimental |

Secure Boot: components are Debian-signed from the distro pool; no
claim is made until a Secure Boot boot test passes on a real host.
arm64 is not a supported release architecture yet.

## 3. Build instructions

```bash
tools/check-build-prereqs.sh     # what you need (docker mode default)
./build-iso.sh                   # amd64/debian -> out/
ARCH=arm64 DISTRO=ubuntu ./build-iso.sh
python3 tools/verify-iso.py --expected-label DAYOOS out/dayoos-*.iso out/SHA256SUMS
```
Full guide: `docs/BUILD.md` (Phase 12 section). No new build system was
introduced — the existing debootstrap + squashfs + xorriso pipeline was
kept and hardened (central config, prereq check, structured logging to
`out/build-<arch>-<distro>.log`, post-build structural verification).

## 4. Boot test results

Not executed (no QEMU here). `tools/boot-test.sh` implements three
modes with explicit semantics — exit 0 PASS (kernel banner + login/
target marker on serial), 1 FAIL, 77 SKIP (tooling unavailable):
`--direct` (extract kernel/initrd from the ISO, boot headlessly),
`--bios` (El Torito), `--uefi` (OVMF). In this sandbox: dry-run OK;
real run correctly returns SKIP/77. CI gains a boot-test job (amd64
direct-kernel) that treats SKIP distinctly from FAIL and uploads
serial logs. GRUB gained a serial-console entry to make headless
boots observable.

## 5. Install test results

Not executed (no QEMU/host). The Phase 10 installer validation
sequence (partition → install → first boot → network/App Center/
Device Manager/Update Center/backup smoke) is documented in the audit
as the host checklist; no welcome-screen-only claim is made.

## 6. Desktop test results

Not executed interactively. Original Dayo branding now ships: GRUB
theme (`branding/grub-theme/`), Plymouth splash (hook
`96-boot-branding.sh`, package added to both lists), wallpaper
(`/usr/share/backgrounds/dayoos-wallpaper.png`), logo (`branding/logo.svg`),
generated deterministically by `tools/make_branding.py`. Splash does
not hide diagnostics (Plymouth `show-messages` behavior is stock;
ESC reveals text). Desktop runtime behavior remains host-verification
work.

## 7. Known bugs / blockers / deferred verification

1. **Blocker (environment):** no Docker/debootstrap/xorriso/QEMU in
   this sandbox; Actions disabled. A real ISO build + boot + install
   cycle on a capable host (or re-enabled Actions) is the next gate.
2. Phase 11 gap found & fixed: `unattended-upgrades` was missing from
   both package lists (auto-security service needs it); added.
3. arm64 ISO correctness (package substitution, EFI) is experimental
   until a host boot proves it.
4. Secure Boot chain unverified end-to-end (shim signing is Debian's;
   our boot of it is untested).
5. Live-mode hardware detection, network-by-default, and installer
   launch from the live session: code paths exist (Phases 10–11) but
   await host evidence.
6. Performance (§8 of the brief): no measurements exist; none invented.
   First host build should record size, build time, boot time.

## 8. Package composition (ISO content optimization)

`tools/report-package-composition.py` (trixie): 104 listed packages —
system/base+apps 60, firmware 12, desktop 10, Dayo components 9,
kernel/boot 4, installer/live 4, network 3, updates 2. Additions must
serve boot/install/update/drivers/backup/Dayo (criteria in
`docs/BUILD.md`). Plymouth (+1) is the only Phase 12 addition.

## 9. Integrity & security

SHA-256 (`SHA256SUMS`) + `release-manifest.json` (build metadata,
git commit, kernel, sizes) + per-ISO package manifest copy +
structured build log. Policy: `docs/RELEASE-POLICY.md` — a checksum
proves download integrity, not source trust; Stable is the only
advertised channel; **no release publishes automatically** (workflow
now requires manual `workflow_dispatch` + `publish_release=true`).
No secrets in the ISO; no ISO files committed (`*.iso`/`out/`
gitignored).

## 10. Files changed (Phase 12)

New: `build/build.conf`, `build/hooks/96-boot-branding.sh`,
`branding/grub-theme/background.png`, `branding/grub-theme/theme.txt`,
`branding/wallpaper.png`, `branding/logo.svg`, `tools/make_branding.py`,
`tools/verify-iso.py`, `tools/check-build-prereqs.sh`,
`tools/boot-test.sh`, `tools/report-package-composition.py`,
`tools/tests/test_release_tools.py`, `docs/DAYO-OS-PHASE12-BUILD-AUDIT.md`,
`docs/RELEASE-POLICY.md`, `docs/SYSTEM-REQUIREMENTS.md`, this report.
Modified: `build-iso.sh` (git sha + log), `build/build.sh` (config,
manifest, wallpaper, verify step), `build/Dockerfile` (python3),
`build/iso/grub.cfg` (serial entry), both package lists (plymouth,
unattended-upgrades), `.github/workflows/build-iso.yml` (verify step,
boot-test job, manifest upload, manual-release gate),
`docs/BUILD.md`, `README.md` (honest claims), architecture plan.

## 11. Tests

135/135 green: backup 25, live 10, compat 18, appcenter 18, devices
20, installer 15, updates 20, release-tools 9 (synthetic ISO9660
parser incl. label/EFI-warning/sha256/extract, script syntax,
workflow-gate invariants). Shellcheck unavailable; `bash -n` used.

## 12. Branch & commits

Branch `arena/3488905e-dayoos`. PR #7 (Phase 11) merged first to keep
phase PRs separate; Phase 12 commit hash recorded in the PR. No
force-push.

## 13. Release readiness assessment

**Not release-ready.** The pipeline is hardened and its tooling
tested, but the defining evidence — a real ISO that boots (UEFI +
BIOS), installs, and reaches the desktop on a capable host — does not
exist yet. Readiness gate: one host build + `verify-iso.py` pass +
boot-test PASS (both modes) + scripted install smoke, then a manual
`publish_release` run (never automatic).

## 14. Next step

Stopped for approval before any Phase 13 work. Recommended immediate
host tasks: enable Docker/QEMU (or re-enable Actions), run the build,
capture boot/install evidence, then revisit the Ubuntu 26.04 base
gate and arm64 with real data.
