# Dayo OS — Final Build Report

**Date:** 2026-12-27
**Branch:** `arena/3488905e-dayoos`
**Formal Dayo OS status:** **NOT READY**

> Dayo OS is **not finished** by the only definition that matters for an
> operating system: there is still **no generated ISO**, therefore no
> checksum to publish, no boot test, no install test, and no first-boot
> evidence. This report records what was fixed and proven locally, what
> remains BLOCKED by environment (with exact evidence), and the precise
> steps a capable host must run to finish the release. Nothing below
> claims a build or boot that did not happen.

Companion document: `docs/DAYO-OS-FINAL-BUILD-AUDIT.md` (architecture, per-feature classification, security review).

## 1. Final Build changes made in this stage

Boot-chain correctness repairs only — no new features, no foundation change:

1. **Unified the live-boot dialect.** ISO payload is now `live/filesystem.squashfs`; GRUB and the QEMU direct harness pass `boot=live components live-media-path=/live username=liveuser hostname=DAYOOS`; Calamares `unpackfs` reads `/run/live/medium/live/filesystem.squashfs`. All dracut-dialect parameters (`rd.live.image`, `root=live:CDLABEL=`) removed from the active build path.
2. **Fixed the ISO verifier for real xorriso images.** Correct ISO9660 name-length/name offsets, plus Rock Ridge `NM` alternate-name parsing so long names (`filesystem.squashfs`, mangled as 8.3 in the raw field) verify correctly. The synthetic-ISO fixture now uses the standard record layout and an odd-length raw name to lock this in.
3. **Removed the initramfs-generator conflict.** `dracut` (metapackage) conflicted with `initramfs-tools`; replaced with `initramfs-tools` and made `live-boot-initramfs-tools` explicit in both suites. Plymouth hook + installer recovery text updated to the initramfs-tools path (`update-initramfs -u -k all`).
4. **Fixed the live-session login path.** The locked `liveuser` previously baked into the squashfs is gone; live-config now creates `liveuser` at boot in the overlay only (`user-setup` added to both lists; `username=liveuser` on the cmdline). The Calamares remove-liveuser safeguard now only deletes the account when the legacy baked-in NOPASSWD file exists, so it can never delete a real user who chose that name.
5. **Fail-loud component check.** `build/build.sh` now aborts if any listed `dayoos-*` meta-package `.deb` failed to build, instead of shipping an ISO silently missing a component.
6. **Docs/SBOM consistency.** SBOMs regenerated (trixie **130**, resolute **129** components); `docs/BUILD.md` CI/disk statements corrected (manual-approval publishing; 20 GB+).

Local assembly proof (interim probe, before the `user-setup` addition): all 22 payload packages assembled from their `debian/install` lists into valid `.deb`s with `dpkg-deb`; the 2 meta-packages have no payload by design and also build as valid empty metas. Every `debian/install` source path resolved. The added `user-setup` package follows the same lists and was verified to exist in both archives.

## 2. ISO build attempt — BLOCKED (environment evidence)

No ISO was produced. `tools/check-build-prereqs.sh` (docker mode) in this sandbox:

```
DAYO OS build prerequisites (mode: docker)
  MISSING docker
  note    build-iso.sh also needs: git (for build id), ~20 GB free disk
  warn    disk space (20100048 KiB available; 20 GiB+ recommended)
RESULT: MISSING prerequisites — build cannot proceed in docker mode.  (exit 1)
```

Tool probe: `docker`, `debootstrap`, `xorriso`, `mksquashfs`, `qemu-system-x86_64`, `podman` — all **ABSENT**. Disk: 21 G total / 20 G available.

CI path is also blocked: `.github/workflows/build-iso.yml` is **active** (id `470182234`) but the account has **GitHub Actions disabled** — a `gh workflow run` dispatch returned HTTP 422 (“Actions has been disabled for this user”) and the run history is empty (0 runs ever). Push/tag triggers therefore cannot be relied on until the repository owner re-enables Actions.

Consequence, stated plainly:

- **ISO file:** none generated → **BLOCKED**
- **SHA256SUMS for an ISO:** none (there is no artifact to hash) → **BLOCKED**
- **Release manifest with ISO size/hash:** not generated (the build script creates it only after a successful ISO write) → **BLOCKED**
- The only release artifacts in-tree are the source-tree SPDX SBOMs under `release/` (130/129 components), regenerated from the corrected package lists.

Expected artifact identity once built on a capable host (unchanged scheme): `out/dayoos-1.0.0-amd64.iso` (+ `SHA256SUMS`, `release-manifest.json`, package manifest) for the default Debian/trixie amd64 build.

## 3. Tests executed (this tree, this stage)

| Suite | Result |
|---|---|
| Full local regression — 22 package suites + `tools/tests` | **891/891 PASS** |
| Release tools (`tools/tests/test_release_tools.py`, incl. synthetic ISO + boot-test dry-run) | PASS (within the 37 tools tests) |
| Installer config (`dayoos-live`) | 10/10 PASS |
| Installer engine (`dayoos-installer`) | 15/15 PASS |
| Shell syntax (`bash -n` build/hooks/tools scripts touched) | PASS |

Per-package counts: accessibility 43, ai 52, appcenter 18, backup 25, cloud 38, compat 18, devices 20, diagnostics 43, files 35, gaming 42, installer 15, live 10, localization 69, maintenance 44, network 65, performance 32, sdk 37, security 39, smarthome 37, studio 63, updates 20, virtual 89, tools 37. **Total 891.**

The 891 are Python unit/CLI/fake-runner tests. They do not include: a real ISO build, QEMU boot, Calamares install, rendered GUIs, Borg/libvirt/podman live runs, or any physical-hardware behaviour. Those remain NOT TESTED/BLOCKED per the audit table.

## 4. Security review (pre-build) — summary

Full detail in the audit (§4). Headline results from the static sweep of the shipped Python/shell:

- No `shell=True`, `os.system`, dynamic `eval/exec`, or `pickle.load` in shipped code (the only hits are negative patterns inside the integration test itself). Subprocess use is structured argv.
- Privileged operations go through pkexec/polkit or an explicitly root-run CLI; destructive disk/format operations are plans or confirmation+typed-device gated; the installer launcher requires confirmation and Calamares re-prompts (`prompt-install: true`).
- The only NOPASSWD sudoers entry was the baked-in liveuser — now removed by design (live-config creates the live user in the overlay only).
- No service binds by default. The one intentional listener (Cloud LAN sharing) is user-started, pairing-code + prompt gated, hash-verified, never auto-executed; it is plaintext on a trusted LAN (documented limitation).
- Secure Boot chain components are the distro-signed shim/GRUB, but the full chain is unverified — **no Secure Boot claim is made** until a host boots it with Secure Boot on.

## 5. Exact steps to finish the release (capable host or re-enabled Actions)

On a host with Docker, ~20 GB+ free disk, and Debian/Ubuntu network access:

```bash
tools/check-build-prereqs.sh        # must report prerequisites satisfied
./build-iso.sh                      # default: dayoos-1.0.0-amd64.iso (Debian trixie)
cat out/SHA256SUMS
cat out/release-manifest.json
python3 tools/verify-iso.py --expected-label DAYOOS out/dayoos-1.0.0-amd64.iso out/SHA256SUMS
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --direct --timeout 300 --keep-log boot-logs
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --bios   --timeout 300
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --uefi   --timeout 300
```

Then, interactively in QEMU/KVM with a **disposable** virtual disk only:
boot the live session (desktop must autologin as `liveuser`), run the
installer end-to-end (erase-disk on the disposable disk), reboot the
installed system, smoke-test the Dayo apps + installer verify
(`dayo-install verify --target /mnt` from live media), and record real
boot/install timings. Only after that evidence exists should
`release/`-style outputs (ISO + SHA256SUMS + manifest) be published —
via the manual `publish_release=true` workflow input, never automatically.

## 6. Final verdict (§17-style)

| Item | Verdict |
|---|---|
| Repository audit Phases 1–29 | **PASS** (complete; see audit classification) |
| Architecture verification (no arbitrary foundation change) | **PASS** |
| Boot-chain dialect repairs (layout/cmdline/verifier/initramfs/live-login) | **PASS** (code + unit-verified; boot itself NOT TESTED) |
| Local regression (891 tests) | **PASS** |
| Security review | **PASS** with documented limitations (no critical shipped-code findings; live enforcement NOT TESTED) |
| Essential desktop/system components present | **PARTIAL** (code complete; host runtime NOT TESTED) |
| Installer functional end-to-end | **NOT TESTED** |
| ISO generation | **BLOCKED** (no Docker/toolchain egress here; Actions disabled account-side) |
| UEFI boot | **NOT TESTED** |
| Legacy BIOS boot | **NOT TESTED** |
| Installed-system first boot | **NOT TESTED** |
| Public release | **FAIL — do not publish** (nothing to publish; C1/C2 stand) |

### Final status: **NOT READY**

- Version: 1.0.0 “Aurora” (channel: development)
- ISO: **not generated** — BLOCKED in this sandbox and in CI (evidence §2)
- Boot/install/GUI evidence: none exists yet; the repaired boot chain must be proven on a capable host (§5)
- Tests: 891 PASS locally; boot/install/host matrix NOT TESTED
- Next step: owner re-enables GitHub Actions **or** provides a Docker/QEMU-capable host; run §5 exactly; only then re-evaluate for INTERNAL TESTING → RELEASE CANDIDATE.
