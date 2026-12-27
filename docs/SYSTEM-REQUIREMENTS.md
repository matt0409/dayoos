# Dayo OS system requirements (minimums for the live/install ISO)

These are the documented minimums; they are not a hardware
compatibility guarantee. Phase 12 verification on a capable host
(UEFI + BIOS installs in QEMU) is still pending — see
`docs/DAYO-OS-PHASE12-RELEASE-REPORT.md`.

## Minimum

- x86_64 PC (amd64 is the primary architecture) with UEFI firmware
  (Secure Boot capable shim ships signed by Debian; verified Secure
  Boot boot pending host testing) or legacy BIOS (amd64 El Torito).
- 2 GB RAM (4 GB recommended for the KDE Plasma desktop).
- 10 GB disk for installation (ext4 or btrfs; the installer creates
  whichever the user selects).
- USB port or DVD drive for the live media; network optional for
  installation, recommended afterward for updates/App Center.

## Architectures

- **amd64**: primary. UEFI + BIOS boot paths are built by
  `build/iso/make-iso.sh`.
- **arm64**: experimental — the same pipeline targets it via QEMU, but
  it is **not** a supported release architecture until a real boot and
  install have been verified.

## Boot modes

UEFI (signed shim, GPT hybrid image), legacy BIOS on amd64 (El
Torito), USB flash media (hybrid ISO), and VM guests (QEMU/KVM;
`tools/boot-test.sh`).
