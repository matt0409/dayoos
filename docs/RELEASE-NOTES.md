# Dayo OS 1.0.0 "Aurora" — Release Notes (pre-release)

> **Status: NOT RELEASED.** These notes describe the 1.0.0
> development snapshot being prepared in Phase 16. No ISO
> artifact has been generated yet (the build/boot harness awaits
> a capable host), so there is nothing to download. This document
> will be finalized with real artifact names, sizes and checksums
> at the first verified build. See `docs/KNOWN-LIMITATIONS.md`.

## What Dayo OS is

Dayo OS is a native, bootable and installable Linux distribution:
a Debian 13 (trixie) base with the KDE Plasma desktop, a live
environment, a guided installer, and an integrated suite of Dayo
system tools. It is distributed as a hybrid ISO (USB/DVD/VM).

## Highlights (implemented; first-boot verification pending)

- **Installer** — guided Calamares-based setup behind a Dayo
  safety layer (preflight checks, explicit confirmation,
  ext4/btrfs).
- **Backup & Recovery** — scheduled rsync/Borg backups, encrypted
  archives, recovery boot entry.
- **App Center** — real apt/Flatpak inventory and transactions.
- **Compatibility Center** — honest detection of Wine/Proton,
  Waydroid, and experimental Darling; nothing proprietary bundled.
- **Device Manager** — sysfs-first hardware inventory and driver
  guidance.
- **Update Center** — security updates classified by source
  archive, with notifications.
- **Performance Center** — live measured monitoring, power
  profiles, protected startup management, benchmarks.
- **Security Center** — nftables firewall (inbound-deny by
  default, rollback-safe), ClamAV on-demand scanning with
  quarantine, Flatpak permission controls, integrity reporting.
- **Release engineering** — reproducible build config, ISO
  structural verification, SPDX SBOM, signing helpers.

## System requirements (minimum)

- x86_64 PC (amd64 primary; arm64 experimental), UEFI (Secure
  Boot can stay on) or legacy BIOS (amd64)
- 2 GB RAM (4 GB recommended), 10 GB disk for installation
- Full details: `docs/SYSTEM-REQUIREMENTS.md`

## Supported boot modes (by design; verification pending)

UEFI (signed shim, GPT hybrid), legacy BIOS on amd64 (El
Torito), USB flash media, QEMU/KVM guests. **None have been
boot-tested yet** — see Known Limitations.

## Compatibility (honest summary)

Native Linux (DEB/Flatpak/AppImage via App Center) is the
supported path. Windows (Wine/Proton) and Android (Waydroid)
runtimes are detected and guided when the user installs them;
macOS (Darling) is experimental/research-only. No universal
compatibility is claimed.

## Verifying a download (once artifacts exist)

```
sha256sum -c SHA256SUMS
gpg --verify SHA256SUMS.asc SHA256SUMS   # once signing is active
```
See `docs/RELEASE-MANIFEST.md`.

## Known issues

See `docs/KNOWN-LIMITATIONS.md` — in short: first ISO build/boot/
install verification is the gating item for calling this a
release.
