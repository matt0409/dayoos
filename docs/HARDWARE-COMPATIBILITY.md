# Dayo OS Hardware Compatibility

Dayo OS ships broad firmware (firmware-linux-free plus the
non-free firmware packages listed in
`docs/LICENSES-AND-ATTRIBUTIONS.md`) because hardware enablement
needs it — but **no hardware model has been tested with a Dayo
boot yet**, because no ISO has booted anywhere. This page
therefore separates *by-design support* from *tested support*
(the honest columns matter more than the rows).

## By-design support (pipeline targets)

| Area | Target | Notes |
|---|---|---|
| CPU | x86_64 (primary), ARM64 (experimental) | No custom kernel; Debian kernels |
| GPU | Intel/AMD (mesa, DKMS-free paths), NVIDIA (nouveau; proprietary via Driver Center guidance) | Renderer reported by Device Manager |
| Wi-Fi/Ethernet | NetworkManager + shipped firmware | Specific chipsets untested |
| Audio | PipeWire/PulseAudio | Untested on hardware |
| Storage | SATA/NVMe/USB, ext4/btrfs installs | LUKS at install time |
| Bluetooth | BlueZ (via network stack) | Untested |
| Cameras/printers/touchpads/monitors | Kernel coverage + KDE stack | Untested per-model |

## Tested support

**None yet.** The first host verification sprint (Phase 16
report §11) will populate this table with the QEMU configurations
actually exercised (UEFI/BIOS, RAM sizes, disk sizes) and any
physical hardware that becomes available. Until then, treat any
specific-model compatibility claim — ours included — as
unverified.

## Minimum hardware

See `docs/SYSTEM-REQUIREMENTS.md` (2 GB RAM / 10 GB disk minimum;
4 GB recommended). A QEMU guest with 4 GB RAM and a 16 GB disk is
the reference configuration for the verification sprint.
