# Dayo OS Phase 16 — Release Preparation Report (§11)

Date: 2026-12-27. Branch `arena/3488905e-dayoos`. This is the
final readiness report for Phase 16 (Release Preparation &
Distribution). **No release was published, tagged, or uploaded
in this phase** — by design (§10/§12: publication requires
explicit maintainer approval after host verification).

## 1. Version: 1.0.0 (SemVer; repo-root `VERSION`)

## 2. Codename: "Aurora" (recorded in build.conf, release
manifest JSON, branded os-release via hook 99, Calamares
versioned name, changelog)

## 3. Linux base: Debian 13 "trixie" (default). Ubuntu 26.04
"resolute" remains a gated spike (`DISTRO=ubuntu`) until VM
evidence exists. No foundation change made in Phase 16.

## 4. Architectures: amd64 (primary). arm64 experimental —
never advertised as supported.

## 5. ISO generation status: **NOT GENERATED.** Attempted
2026-12-27 in the working environment: `./build-iso.sh` →
`Docker is required but not found` (rc=1). docker, debootstrap,
xorriso, mksquashfs, qemu-system-x86_64 and gpg are all absent
from this sandbox, so no ISO build, boot test, or signature is
executable here. This is the same environment limitation as
Phase 15 C1 — the pipeline is unchanged and ready for a capable
host; hooks 97/98 were in fact fixed for that first real build.

## 6. Exact ISO path: none (no artifact exists). Pipeline
target: `out/dayoos-1.0.0-<arch>.iso` (gitignored, never committed).

## 7. ISO size: N/A (no artifact).

## 8. SHA-256: N/A for any ISO (none exists). SBOM files and
committed artifacts are checksum-verifiable via git.

## 9. Signature status: **unsigned — by correct refusal.** No
maintainer GPG key exists yet. `tools/sign-release.sh` was
exercised: without gpg it exits 1 creating nothing; with artifacts
missing it exits 1 saying so. No signature was fabricated, and
no signed status is claimed anywhere.

## 10. SBOM status: **generated.** SPDX 2.3 JSON for both suites:
`release/dayoos-1.0.0-trixie-amd64.spdx.json` (116 components)
and `release/dayoos-1.0.0-resolute-amd64.spdx.json` (115),
produced by `tools/make_sbom.py` from the build package lists.
Versions are NOASSERTION pre-build (stated in-file); existing
variants regenerate from a built manifest with exact versions.
Licensing: Dayo components MIT (verified in-file); third-party
authoritative licenses live in-image at
`/usr/share/doc/<pkg>/copyright` — see
`docs/LICENSES-AND-ATTRIBUTIONS.md` (incl. the non-free-firmware
inventory and redistribution terms).

## 11. Test matrix (§5) — honest statuses

Statuses use only PASS / FAIL / PARTIAL / NOT TESTED /
NOT SUPPORTED. Nothing below is PASS without evidence.

| Area | Item | Status | Evidence |
|---|---|---|---|
| Boot | UEFI boot (signed shim) | NOT TESTED | No QEMU/host; C1 |
| Boot | Legacy BIOS (El Torito) | NOT TESTED | No QEMU/host; C1 |
| Boot | Live session → desktop | NOT TESTED | C1+C2 |
| Boot | Shutdown/restart | NOT TESTED | C1 |
| Install | Automatic partitioning install | NOT TESTED | C1 |
| Install | Manual partitioning | NOT TESTED | C1 |
| Install | First boot after install | NOT TESTED | C1 |
| Install | Updates after install | NOT TESTED | C1 (Update Center unit-tested) |
| Apps | Native apps present | PARTIAL | Packaging/unit tests pass; no rendered GUI (C2) |
| Apps | Flatpak/AppImage install | PARTIAL | Commands unit-tested; no live daemon here |
| Apps | Wine/Proton guidance | PARTIAL | Detection unit-tested; runtime NOT SUPPORTED as bundled (by policy/user-installed) |
| Apps | Waydroid guidance | PARTIAL | Detection unit-tested; user-installed only |
| Apps | Darling | NOT SUPPORTED | Research-only by policy |
| System | Hardware inventory | PARTIAL | sysfs logic unit-tested; no physical model tested |
| System | Audio/network/display/storage | PARTIAL | Code-tested; host-unverified |
| System | Security Center enforcement | PARTIAL | nft/ClamAV code + tests; binaries absent here (H3) |
| System | Performance Center | PARTIAL | Measurement code + tests; live deltas vary by host (Phase 13) |
| System | Backup/Restore | PARTIAL | rsync engine tested; Borg absent in sandbox |
| System | Notifications | PARTIAL | Dedup logic tested; no desktop session here |
| Unit suite | 234 automated tests | PASS | 224 (Phases 6–15) + 10 (Phase 16), same-tree rerun |

## 12. Documentation created/updated (§6 set)

Created: `CHANGELOG.md`, `SECURITY.md`, `docs/RELEASE-NOTES.md`,
`docs/HARDWARE-COMPATIBILITY.md`, `docs/LICENSES-AND-ATTRIBUTIONS.md`,
`docs/RECOVERY-GUIDE.md`, `docs/RELEASE-MANIFEST.md`,
`docs/DAYO-OS-PHASE16-AUDIT.md`, this report.
Updated: `README.md` (status), `docs/RELEASE-POLICY.md`
(versioning + signing), `docs/KNOWN-LIMITATIONS.md` (Phase 16 note).
Already present and verified consistent: `docs/INSTALL.md`,
`docs/SYSTEM-REQUIREMENTS.md`, `BUILDING.md`.

## 13. Licensing audit (§8): complete for the pre-build state —
Dayo MIT preserved; Debian archive per-package terms (in-image
copyright files); non-free-firmware set inventoried with terms;
no proprietary payloads bundled; SPDX SBOMs generated (§10).

## 14. Known bugs/limitations: see `docs/KNOWN-LIMITATIONS.md`
(hooks 97/98 latent defect **fixed** in this phase; C1/C2/H1–H3
carried below). No known *regression* introduced by Phase 16 —
full suite green (§11 last row).

## 15. Remaining blockers (must clear before RC)

C1 first ISO build+boot+install verification on a Docker/QEMU
host; C2 GUI smoke; H1 arm64 boot; H2 Secure Boot boot; H3 live
security enforcement verification; maintainer GPG key creation.
Host sprint checklist: `./build-iso.sh` → `tools/verify-iso.py`
→ `tools/boot-test.sh` → QEMU install smoke → `tools/sign-release.sh`
→ manual `publish_release=true` workflow run.

## 16. Branch/commit IDs

Branch `arena/3488905e-dayoos`; base `origin/main` tip
`d41ce2420c80395b8580ea405390f748f9806f1f` (PR #11 merged).
Phase 16 commit: this branch's HEAD after this report (see git
log; report intentionally does not self-reference its own hash).

## 17. Public-release readiness: **NOT READY.** No artifact
exists to publish; blockers C1/C2/H1–H3 stand. Distribution
infrastructure is documented (`docs/RELEASE-MANIFEST.md`,
RELEASE-POLICY) but deliberately unused.

## Final status: **NOT READY**

- Version: 1.0.0 "Aurora" (channel: development)
- ISO: not generated (no Docker/QEMU in sandbox)
- Signature: none (correctly refused; no key)
- SBOM: generated (SPDX 2.3, both suites)
- Tests: 234 PASS; boot/install/host matrix NOT TESTED (§11)
- Next step: host verification sprint (§15), then re-evaluate
  for INTERNAL TESTING → RELEASE CANDIDATE.
