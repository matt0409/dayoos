# Building DAYO OS

> **Architecture direction:** the build currently targets Debian 13
> (Trixie). A migration to Ubuntu LTS is planned but **not yet adopted** —
> see [DAYO-OS-ARCHITECTURE-PLAN.md](DAYO-OS-ARCHITECTURE-PLAN.md) for the
> inspection, migration requirements, and approval gates. Until a switch is
> approved, everything below describes the Debian-based build.

## Requirements

- [Docker](https://www.docker.com/) (with the daemon running)
- ~10 GB free disk for the builder + rootfs
- Internet access (downloads Debian packages)

## Quick build

```bash
./build-iso.sh
```

This builds for your host architecture and writes
`out/dayoos-<version>-<arch>.iso` + `out/SHA256SUMS`.

## Build for a specific architecture

```bash
ARCH=amd64 ./build-iso.sh   # Intel/AMD PCs & laptops
ARCH=arm64 ./build-iso.sh   # Raspberry Pi, ARM laptops, SBCs
```

## How it works

```
build-iso.sh ──► docker build build/ ──► dayoos-builder image
                     │
                     ▼
              docker run … build/build.sh
                     │
        debootstrap trixie ──► install packages.list ──► chroot hooks
                     │
        mksquashfs ──► kernel/initrd ──► make-iso.sh (hybrid ISO)
                     │
                     ▼
              out/dayoos-*.iso
```

- **Base:** Debian 13 (Trixie), minbase debootstrap
- **Desktop:** KDE Plasma via `packages.list`
- **Installer:** Calamares (live session → install)
- **Boot:** signed shim + GRUB (UEFI Secure Boot) and El Torito (legacy BIOS)
- **Compression:** zstd squashfs, level 19

## Customizing

| What | Where |
|---|---|
| Add/remove packages | `build/packages.list` |
| Boot menu entries | `build/iso/grub.cfg` |
| ISO layout / EFI | `build/iso/make-iso.sh` |
| Locale / user / cleanup | `build/hooks/*.sh` |
| Version | `VERSION` file at repo root |
| Branding (wallpaper, GRUB theme) | `branding/` |

## CI

GitHub Actions (`.github/workflows/build-iso.yml`) builds both architectures
on every push to `main`, and publishes a **GitHub Release** (ISOs + source
zip + checksums) on every `v*` tag:

```bash
git tag v1.0.0
git push origin v1.0.0
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `docker: command not found` | Install Docker and start the daemon |
| Build fails at debootstrap | Check internet; retry. The apt cache volume speeds up retries |
| `permission denied` on `/work` | Docker needs `SYS_ADMIN` — already set in `build-iso.sh` |
| ISO won't boot | Test with `qemu-system-x86_64 -cdrom out/*.iso` (install `qemu`) |
