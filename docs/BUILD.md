# Building DAYO OS

> **Architecture direction:** the build currently targets Debian 13
> (Trixie). A migration to Ubuntu LTS is planned but **not yet adopted** —
> see [DAYO-OS-ARCHITECTURE-PLAN.md](DAYO-OS-ARCHITECTURE-PLAN.md) for the
> inspection, migration requirements, and approval gates. Until a switch is
> approved, everything below describes the Debian-based build.

## Requirements

- [Docker](https://www.docker.com/) (with the daemon running)
- 20 GB+ free disk for the builder + rootfs
- Internet access (downloads Debian packages)

## Quick build

```bash
./build-iso.sh
```

This builds for your host architecture and writes
`out/dayoos-<version>-<arch>.iso` + `out/SHA256SUMS`.

## Build on the Ubuntu base (migration spike)

```bash
DISTRO=ubuntu ./build-iso.sh   # Ubuntu 26.04 LTS based ISO (amd64 first)
```

Before trusting an Ubuntu list change, verify every package name inside the
target container (see `tools/check-distro-packages.sh`):

```bash
docker run --rm -v "$PWD":/src -w /src ubuntu:26.04 \
    bash tools/check-distro-packages.sh resolute --update
docker run --rm -v "$PWD":/src -w /src debian:trixie \
    bash tools/check-distro-packages.sh trixie --update
```

The default remains Debian/trixie until an Ubuntu-based ISO passes the VM
boot gate in `docs/DAYO-OS-ARCHITECTURE-PLAN.md`.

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
        debootstrap trixie ──► install packages.${SUITE}.list ──► chroot hooks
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
| Add/remove packages | `build/packages.${SUITE}.list` |
| Boot menu entries | `build/iso/grub.cfg` |
| Installer (Calamares) config | `packages/dayoos-live/etc/calamares/` (+ `usr/lib/dayoos/remove-liveuser.sh`) |
| ISO layout / EFI | `build/iso/make-iso.sh` |
| Locale / user / cleanup | `build/hooks/*.sh` |
| Version | `VERSION` file at repo root |
| Branding (wallpaper, GRUB theme) | `branding/` |

## CI

GitHub Actions (`.github/workflows/build-iso.yml`) builds both architectures
on push/PR/manual dispatch and uploads artifacts. Publishing a
**GitHub Release** is manual-approval only: a maintainer runs the workflow
with `publish_release=true`. Tag pushes build artifacts but never publish.

## Troubleshooting

| Problem | Fix |
|---|---|
| `docker: command not found` | Install Docker and start the daemon |
| Build fails at debootstrap | Check internet; retry. The apt cache volume speeds up retries |
| `permission denied` on `/work` | Docker needs `SYS_ADMIN` — already set in `build-iso.sh` |
| ISO won't boot | Test with `qemu-system-x86_64 -cdrom out/*.iso` (install `qemu`) |


## Phase 12 release engineering

### Centralized build configuration

Release identity lives in `build/build.conf` (name, VOLID, channel,
version override, build id). Environment variables override it.
`build-iso.sh` also passes the git commit (`DAYO_GIT_SHA`) so the
build id in `out/release-manifest.json` identifies the exact source.

### Prerequisite check (run first)

```bash
tools/check-build-prereqs.sh          # docker mode (default)
tools/check-build-prereqs.sh --native # native tools mode
```

Exit 1 lists exactly what is missing. Docker mode needs Docker + git +
~20 GB free disk.

### Build + automatic artifact verification

```bash
./build-iso.sh                      # amd64 / debian
ARCH=arm64 DISTRO=ubuntu ./build-iso.sh
cat out/SHA256SUMS
cat out/release-manifest.json       # version, build id, sha256, kernel…
cat out/packages-*.manifest.txt     # 1 package per line (installed)
```

`build.sh` verifies the finished ISO structurally with
`tools/verify-iso.py` (label, squashfs, kernel/initrd, GRUB config,
EFI binary) and fails the build if the artifact does not parse back.

### Independent ISO verification

```bash
python3 tools/verify-iso.py --expected-label DAYOOS out/dayoos-*.iso out/SHA256SUMS
python3 tools/report-package-composition.py build/packages.trixie.list
```

### Automated boot testing (capable host)

```bash
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --direct   # kernel+serial
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --bios     # El Torito
tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso --uefi     # OVMF
```

Exit codes: 0 pass, 1 fail, 77 skip (QEMU/OVMF unavailable). The harness
distinguishes automated smoke checks from interactive testing; CI runs
the amd64 direct-kernel variant and uploads serial logs.

### Clean vs incremental

`build-iso.sh` rebuilds the rootfs from scratch each run (debootstrap);
the CI cache on `apt-archives` is what makes repeat builds fast.
Delete `out/` and the Docker image
(`docker rmi dayoos-builder:amd64-debian`) for a fully clean build.

### Package addition criteria

Boot/network/install/hardware/desktop essentials stay; additions must
serve one of: boot, install, update, drivers, backup, or the Dayo
components. `tools/report-package-composition.py` is the review
baseline (104 listed packages on trixie at Phase 12, incl. the
Phase 11 `unattended-upgrades` fix).

### Performance

No benchmarks are claimed yet: the development sandbox has no
Docker/QEMU. Measure on the capable host with `time ./build-iso.sh`,
the boot-test elapsed time, and `du -h out/*.iso`, then record results.
