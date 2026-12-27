# DAYO OS

**DAYO OS** is a free, fast, and friendly Linux distribution — built on
**Debian 13 (Trixie)** with the **KDE Plasma** desktop. It ships as a single
bootable **ISO** that runs live from USB or DVD, and installs to any PC,
laptop, or ARM device in minutes.

> *Dayo* — Filipino for "here you go." DAYO OS is here for everyone.

## Download

| File | What it is |
|---|---|
| `dayoos-<version>-amd64.iso` | 64-bit PC / laptop (Intel & AMD) |
| `dayoos-<version>-arm64.iso` | ARM64 devices (Raspberry Pi 4/5, ARM laptops, SBCs) |
| `dayoos-<version>-source.zip` | Full source code of this repository |

No public ISO has been published yet (pre-release — see *Architecture
status* below). When releases are published they will appear on the
[Releases page](https://github.com/matt0409/dayoos/releases), and every
ISO will ship with a `SHA256SUMS` file so you can verify your download:

```bash
sha256sum -c SHA256SUMS
```

## Install in 3 steps

1. **Write the ISO to a USB stick** (8 GB or larger) with
   [Rufus](https://rufus.ie/) (Windows), [Ventoy](https://www.ventoy.net/)
   (Windows/Linux), or `dd` (Linux/macOS):

   ```bash
   sudo dd if=dayoos-*.iso of=/dev/sdX bs=4M status=progress && sync
   ```

   > ⚠️ Replace `/dev/sdX` with your USB stick's device (check with
   > `lsblk`). This erases the stick.

2. **Boot from the stick** — restart the device and press the boot-menu key
   (`F12`, `F8`, `Esc`, or `F2` depending on the brand). Pick **"Try DAYO OS"**
   to test it live, or **"Install DAYO OS"** to go straight to the installer.

3. **Follow the installer** — pick your language, keyboard, timezone, and
   disk, then let it finish. Restart, remove the stick, and you're in.

📖 Full guide: [docs/INSTALL.md](docs/INSTALL.md)

## Architecture status

Dayo OS is a native, bootable Linux distribution (this ISO track). The
current build base is **Debian 13 (Trixie)**; migration to an **Ubuntu LTS**
base is assessed — not yet adopted — in
[docs/DAYO-OS-ARCHITECTURE-PLAN.md](docs/DAYO-OS-ARCHITECTURE-PLAN.md).
The browser Web OS under `dayo-os/` is a preserved prototype/reference and
is not part of the ISO.

**Release status: pre-release (Final Build audit complete; NOT READY
for publication — no ISO has been generated yet).** All native components
(Phases 6–29) are implemented and unit-tested (**891 tests pass**), and the
Final Build repaired the live-boot/initramfs dialect, the ISO verifier,
and the live-session login path — but **no ISO has yet been built or
boot-tested on real hardware/VM**: this sandbox lacks Docker/QEMU and
Debian-mirror egress, and GitHub Actions is disabled account-side. See
[docs/DAYO-OS-FINAL-BUILD-REPORT.md](docs/DAYO-OS-FINAL-BUILD-REPORT.md)
and [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md) before
downloading or publishing anything.

## Features

- **Debian 13 base** — rock-solid, 5 years of security updates, huge package pool
- **KDE Plasma desktop** — fast, beautiful, fully customizable
- **Live session** — try everything before installing; nothing is touched
- **Calamares installer** — friendly graphical installer, works on any device
- **amd64 primary** — x86_64 PCs/laptops; ARM64 is experimental until verified on hardware/VM
- **UEFI + legacy BIOS hybrid ISO** — ships the Debian-signed shim for UEFI; Secure Boot boot is pending host verification
- **Dayo Security Center** — nftables firewall with lockout-safe rollback, ClamAV on-demand scanning + quarantine, Flatpak permission controls, LUKS/Secure-Boot/integrity status, and a transparent assessment (no fake scores, no simulated protection)
- **Dayo Performance Center** — live measured CPU/RAM/GPU/storage/network monitoring, guarded startup & service management, power profiles, diagnostics and reversible optimizations (no fake scores, no auto-kills)
- **Dayo AI** — native on-device assistant: offline Dayo OS guide with live system data, local Ollama/llama.cpp models, opt-in cloud providers (your own keys, secure storage), allowlisted confirmation-gated actions with audit log, untrusted-safe file assistance, and push-to-talk voice (no wake word, no continuous recording; cloud off by default)
- **Dayo Gaming Center** — real game-library discovery (Steam manifests/desktop/custom), compatibility database separating Dayo-tested/user results from labelled ProtonDB community data, runtime detection+guidance (Steam/Wine/Proton/Lutris/Heroic/Bottles — never bundled/silently installed), Vulkan/GPU analysis, controller inventory, gaming performance launch plans + reversible Gaming Mode, network diagnostics, entertainment players/library, and LAN streaming status (never auto-started/exposed; firewall untouched)
- **Dayo Maintenance Center** — measured system health (15 real checks, statuses only, no score), automated maintenance tasks with dry-run plans and confirmation (systemd-timer scheduling, auto-safe only), guided automatic recovery (detect → explain → recovery point → allowlisted pkexec repair → verify), GRUB boot inspection + recovery/safe-graphics entries, diagnostics center with redacted exports, crash reporting, support lifecycle facts, kernel/storage inventories, throttled notifications (Phase 19; reuses Backup/Update/Performance/Device/Security engines)
- **Dayo SDK & Developer Platform** — `dayo` CLI (doctor/create/validate/
  build/test/run/package/install), `dayo_sdk` library (system-info/
  notification/settings/file APIs, AppStream manifest generation +
  validation, permission linting → Flatpak sandbox args, real DEB
  packaging), 12 official templates, Developer Workbench; Qt 6/PyQt6
  framework on the KDE base, toolchains detected never bundled (Phase 20)
- **Dayo Cloud** — optional, off by default: `dayo-cloud` CLI + Cloud
  Manager; Dayo ID OIDC client (no Dayo-operated backend), local/WebDAV
  sync with preserved conflicts and an offline queue, settings sync
  (preview → confirm → backup → apply), verification-gated cloud backup,
  paired LAN sharing with hash-verified transfers, clipboard
  sensitive-content policy, policy-first remote access (off, audited,
  no listener). The OS is fully functional offline (Phase 21)
- **Dayo Smart Home** — optional, off by default: Home Assistant (REST +
  WebSocket) and MQTT clients for services you run, Zigbee2MQTT bridge
  reading, EXPERIMENTAL Matter/Thread detection, Phase 9 Bluetooth,
  permission-gated LAN discovery, safety-gated device control; see
  docs/SMART_HOME_OVERVIEW.md (Phase 22)
- **Dayo Accessibility** — optional inclusive-experience layer: verified
  KDE settings (text/interface scale, high contrast, cursor, reduced
  motion, AccessX keys) with undo, Orca screen-reader management, local
  TTS (Piper/eSpeak/Speech Dispatcher) + whisper dictation, hearing
  levers, on-screen keyboard, validated profiles; see
  docs/ACCESSIBILITY_OVERVIEW.md (Phase 23)
- **Dayo Localization** — Language Center + `dayo-lang` CLI: display-language
  priority (English fallback), independent region formats, keyboard layouts,
  timezone, fonts/scripts, SHA-256-verified language packs, computed
  translation coverage (no language claimed fully supported yet); see
  docs/LOCALIZATION_OVERVIEW.md (Phase 24)
- **Dayo Network Center** — Wi-Fi/Ethernet/DNS/VPN/proxy management over
  NetworkManager (no competing manager), firewall delegation to Security
  Center, live interface monitoring, diagnostics toolkit, opt-in speed
  test, capability-gated hotspot, AI intents; see
  docs/NETWORK_CENTER_OVERVIEW.md (Phase 25)
- **Dayo File Manager & Storage Center** — real-filesystem browsing
  (XDG places, recent, freedesktop Trash shared with Dolphin), live +
  opt-in metadata search, statvfs/lsblk storage truth, analyzer with
  SHA-256 duplicates, guarded cleanup preview, udisks disk actions with
  typed-confirmation format/fsck plans, SMART health (unknown when
  unsupported), safe archives/previews, credential-free network
  locations; see docs/FILE_MANAGER_OVERVIEW.md (Phase 26)
- **Dayo System Diagnostics Center** — live monitoring synthesis over
  /proc, /sys and systemd (no daemon, no fake scores): dashboard with
  honest normal/warning/critical/unknown statuses, process manager
  with protected signals, systemd service manager, journal/kernel log
  center with error grouping, boot diagnostics, hardware/sensor
  inventories, crash analysis, transparent health checks, redacted
  TXT/JSON/HTML reports, deduped alerts, AI troubleshooting over
  verified facts; see docs/SYSTEM_DIAGNOSTICS_OVERVIEW.md (Phase 27)
- **Dayo Development Studio** — native IDE/visual builder over the
  Phase 20 SDK: templates, visual designer generating editable
  PyQt6 source (manual edits protected), confined editor, delegated
  build/test/run supervision, real .deb packaging (Flatpak/AppImage
  manifests validated), safe git, extension manifests, local-first
  AI assistance; see docs/DAYO-OS-PHASE28-REPORT.md (Phase 28)
- **Dayo Virtualization Center** — libvirt/QEMU VMs (XML definitions
  + virsh lifecycle, UEFI/BIOS, snapshots), Podman-first rootless
  containers & digest-verified images, Bubblewrap sandboxes,
  NAT/isolated/bridged virtual networks (exposure-gated), qemu-img
  disk/storage management, Phase 27 monitoring + Phase 6 backups;
  every capability probed live, heavy tools optional via App
  Center; see docs/DAYO-OS-PHASE29-REPORT.md (Phase 29)
- **Dayo Backup & Recovery** — native backup manager with verified restores, scheduled backups with retention, encrypted Borg archives, and a recovery boot entry that works even if the desktop won't start
- **Offline-ready** — full firmware set included, Wi-Fi works out of the box
- **Lightweight** — see [docs/SYSTEM-REQUIREMENTS.md](docs/SYSTEM-REQUIREMENTS.md) for minimums

## Build it yourself

Requires [Docker](https://www.docker.com/). One command builds the ISO:

```bash
./build-iso.sh
```

The finished ISO lands in `./out/` with `SHA256SUMS` and a
`release-manifest.json`. Release identity is centralized in
`build/build.conf`; run `tools/check-build-prereqs.sh` first, and
`tools/verify-iso.py` + `tools/boot-test.sh` after a build. Releases
are manual-approval only — see [docs/RELEASE-POLICY.md](docs/RELEASE-POLICY.md).
Full build docs: [docs/BUILD.md](docs/BUILD.md).

## Project layout

```
build-iso.sh            # one-command ISO builder (Docker)
build/
  Dockerfile            # builder container (Debian 13 + build tools)
  build.sh              # runs inside the container: rootfs → squashfs → ISO
  packages.{trixie,resolute}.list         # packages installed into the image
  iso/
    grub.cfg            # boot menu (UEFI + BIOS)
    make-iso.sh         # hybrid ISO writer (EFI shim + El Torito)
  hooks/                # chroot hooks (locale, cleanup, manifest)
packages/               # DAYO OS meta-packages (base / desktop / live)
branding/               # logo, wallpaper, GRUB theme
docs/                   # INSTALL.md, BUILD.md
tools/                  # verify-iso.sh and helpers
.github/workflows/      # CI: builds ISOs + source zip on every release
```

## License

MIT — see [LICENSE](LICENSE). DAYO OS is built on Debian and KDE Plasma,
both free software under their respective licenses.

---

*Made with ❤️ in the Philippines. Mabuhay!*
