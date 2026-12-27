# Dayo OS Phase 16 — Repository & Release Audit (§1)

Date: 2026-12-27. Scope: whole repository after the Phase 15 QA
merge (PR #11, `d41ce24`). This audit identifies the actual build
system, release configuration, unfinished work, and blockers —
before any release-preparation changes were made.

## Identity (as found)

| Item | Value |
|---|---|
| Product | Dayo OS |
| Version | `1.0.0` (repo-root `VERSION`) |
| Codename | **none recorded anywhere** (set to *Aurora* in Phase 16) |
| Channel | `development` (`build/build.conf`) — never `stable` |
| Base | Debian 13 "trixie" default; Ubuntu 26.04 "resolute" spike (`DISTRO=ubuntu`) |
| Architectures | amd64 (primary), arm64 (experimental) |
| Desktop | KDE Plasma / SDDM |
| Package manager | apt/dpkg (+ Flatpak via App Center runtime paths) |
| Bootloader | GRUB (EFI signed-shim path + El Torito BIOS on amd64), Plymouth |
| ISO build | Docker builder image → `debootstrap` → squashfs → `xorriso` hybrid ISO (`./build-iso.sh`, `build/build.sh` + hooks 60–98), per-build `release-manifest.json` + SHA-256 |
| Installer | Calamares with Dayo safety layer (Phase 10) |
| License (root) | MIT |

## Repository state (as found)

- Branch `arena/3488905e-dayoos`; `origin/main` tip `d41ce24`
  (PR #11 merged 2026-12-27). No tags, no GitHub releases, no
  published artifacts — ever.
- 224 automated tests passing (Phase 15). All 8 native engines
  import together; cross-component APIs verified.
- Release workflow exists but is manual-gated
  (`publish_release=true`); GitHub Actions dispatch returns 422
  in this environment, so no CI build can be triggered from here.
- Sandbox tooling: **docker, qemu-system-*, debootstrap, xorriso,
  mksquashfs, gpg all absent** → no ISO build, boot test, or
  signature is executable in this environment.

## Defects found by this audit (fixed in Phase 16)

1. **Latent build bug (hooks 97/98).** `build/build.sh` runs hooks
   *inside* the chroot (`chroot $ROOTFS bash -e /tmp/hook.sh`), so
   `$ROOTFS` is unset there. Hooks 97 (performance) and 98
   (security) nevertheless referenced `$ROOTFS/...` and tried a
   nested `chroot "$ROOTFS" ... systemctl enable` — which silently
   no-opped (errors swallowed by `|| true`). Effect: on a real
   build, `power-profiles-daemon` and `nftables` enablement from
   those hooks never happened. **Fixed**: hooks rewritten to
   in-chroot absolute paths (hook 60 was already correct).
   Phase 15's `bash -n` syntax check could not catch this semantic
   class of bug; a regression test now forbids `$ROOTFS` in hook
   code.
2. **No codename/version identity.** VERSION existed (1.0.0) but no
   codename, no branded `/etc/os-release` beyond debootstrap
   defaults, and Calamares branding had no logo key/asset.
   **Fixed**: codename *Aurora* in build.conf, manifest JSON,
   hook 99 → `/etc/os-release`, Calamares `logo.png` + versioned
   name, generated from the existing deterministic branding
   pipeline.
3. **No changelog, no top-level security policy, no release docs
   set** (only RELEASE-POLICY/INSTALL/SYSTEM-REQUIREMENTS existed).
   **Fixed** (§6 below).
4. **No SBOM tooling.** `tools/make_sbom.py` added (SPDX 2.3);
   pre-build SBOMs committed under `release/`.

## Blockers (unchanged from Phase 15; documented, not waived)

| ID | Blocker | Impact | Recommended fix |
|---|---|---|---|
| C1 | No ISO has ever been built or boot-tested (needs Docker + QEMU host) | Cannot claim a bootable/installable release; version 1.0.0 cannot ship as RC | Host sprint: `./build-iso.sh` → `tools/verify-iso.py` → `tools/boot-test.sh` (UEFI+BIOS) → install smoke in QEMU. §11 of the report lists the exact matrix |
| C2 | All 8 Qt GUIs never rendered (no PyQt6/display in sandbox) | Runtime GUI defects (early widget access, layout) undetectable here | First GUI smoke on the host build; fix-on-sight |
| H1 | arm64 never booted | arm64 must stay labelled experimental; do not advertise | QEMU `virt` + real SBC once C1 passes |
| H2 | Secure Boot boot unverified (signed shim chain is by-design) | SB claims must stay conditional | UEFI+SB QEMU boot; `mokutil --sb-state` evidence |
| H3 | Real nftables/ClamAV/Calamares enforcement unverified (binaries absent here) | Phase 14 protections are code-reviewed, not host-proven | Security Center live checks on the host VM |
| — | No maintainer GPG key | Artifacts checksum-only; signing script refuses correctly | Maintainer generates offline key; `tools/sign-release.sh` |

## What Phase 16 changed (with no Phase 16 publication)

- Identity: codename *Aurora*; branded os-release (hook 99);
  Calamares logo + versioned name; logo generated deterministically
  by `tools/make_branding.py` (existing wallpaper/GRUB hashes
  verified unchanged).
- Bug fix: hooks 97/98 `$ROOTFS` in-chroot defect (+ regression
  test).
- Versioning: SemVer + Keep-a-Changelog `CHANGELOG.md`; channel
  honesty rules in `docs/RELEASE-POLICY.md` (development only
  today; a dev build is never labelled stable).
- Integrity/SBOM: `tools/make_sbom.py` (SPDX 2.3, list- and
  manifest-driven), pre-build SBOMs for trixie/resolute in
  `release/`; `tools/sign-release.sh` (detached GPG, refuses
  without key, never generates keys).
- Docs (§6 set): README status, CHANGELOG, SECURITY.md,
  RELEASE-NOTES, HARDWARE-COMPATIBILITY, LICENSES-AND-ATTRIBUTIONS,
  RECOVERY-GUIDE, RELEASE-MANIFEST; RELEASE-POLICY + KNOWN-
  LIMITATIONS updated. Installation/system-requirements/build
  instructions already existed and were verified consistent.
- 10 new tests (`tools/tests/test_phase16_release.py`).

**Nothing was tagged, released, uploaded or announced.** The
manual `publish_release=true` gate is unchanged.
