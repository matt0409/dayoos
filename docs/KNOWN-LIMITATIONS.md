# Dayo OS — Known Limitations (Phase 15 QA)

Consolidated, honest status as of Phase 15 (2026-12-27). Anything
listed here is **not** release-verified. This page is the single
place release claims must be checked against.

## Release blockers (Critical)

1. **No ISO has ever been built or boot-tested.** The development
   sandbox has no Docker/debootstrap/xorriso/QEMU, and GitHub
   Actions is currently disabled account-side. The build pipeline
   is hardened and its tooling tested (Phase 12), but UEFI boot,
   BIOS boot, live desktop, installation, and first boot are all
   **unverified on any machine**. Dayo OS is therefore
   **not production-ready** and no public release may be published
   until a real ISO boots and installs on a capable host/VM.
2. **GUI applications have never been run.** No PyQt6/display
   exists in the sandbox; all GUIs are compile-, symbol- and
   pattern-verified against the Phase 11 corrections, with engines
   fully unit-tested — but widgets have never rendered. Expect
   first-boot GUI bugs; budget host-testing time for them.

## High

3. **arm64 is experimental.** The pipeline targets it via QEMU;
   nothing arm64 has booted. amd64 is the only primary architecture.
4. **Secure Boot boot unverified.** Components are Debian-signed
   (shim pool); whether the full chain boots Dayo is untested.
   Leave Secure Boot on; do not disable it as a workaround.
5. **Real enforcement paths unverified**: nftables rule loading,
   ClamAV scans (incl. the harmless EICAR test file), Flatpak
   overrides, Calamares partitioning/install, LUKS creation,
   Widevine/Wine/Waydroid/Darling runtime behavior. All are
   fixture/fake-runner proven only.

## Medium

6. Per-application firewall egress rules are not offered
   (nftables cannot attribute connections to binaries reliably).
7. No real-time antivirus (on-demand ClamAV only; signatures
   require FreshClam, whose service is off by default).
8. Screen-brightness control is not in Performance Center
   (desktop-owned); KWin effect reduction is session-scoped.
9. `vm.swappiness` and kernel memory settings are never
   auto-changed (recommendation-only by policy).
10. Internal helpers (`_run`, formatters) are duplicated across
    the eight engines by design (each package ships standalone);
    refactors must keep cross-imports working.

## Tested vs untested (summary)

| Area | Code tests | Real-system execution |
|---|---|---|
| Backup/restore engines | 25 unit | Borg/rsync absent in sandbox |
| Installer config + engine | 25 unit | No VM install yet |
| Compat detection | 18 unit | No Wine/Waydroid present |
| App Center engine | 18 unit | No apt transactions run |
| Device Manager engine | 20 unit | Partial (sandbox /proc/sys) |
| Update Center | 20 unit | apt-cache only |
| Performance Center | 32 unit | Live /proc readings verified |
| Security Center | 39 unit | /proc readings verified |
| ISO build/boot/install | 9 tool tests | **Never executed** |
| GUIs (8 apps) | compile/symbol | **Never rendered** |

## Hardware support statement

No hardware compatibility is claimed beyond "the pipeline
targets x86_64 PCs/laptops (primary) and arm64 experiments".
Firmware sets ship in the ISO, but Wi-Fi/GPU/audio/printer
behavior on specific models is untested until host verification.

## Phase 16 update (release preparation)

Versioning, codename ("Aurora"), changelog, SBOM generation,
signing tooling, os-release/installer branding, and the full
release documentation set are prepared. **Blockers C1/C2 above
are unchanged**: until a first ISO is built and boot/install
verified on a capable host, Dayo OS must not be described as a
release candidate or published. Current formal status:
**NOT READY** (see `docs/DAYO-OS-PHASE16-RELEASE-REPORT.md`).

## Phase 17 update (Dayo AI)

Dayo AI (Phase 17) is implemented and unit-tested (52 new
tests; 286 total). Honest limits:

- The Qt GUI has been compiled but never rendered (no
  PyQt6/display here — blocker C2 class). Runtime GUI defects
  remain possible until first host smoke.
- No real local model has run: Ollama/llama.cpp absent here.
  Provider protocols are proven against loopback stub servers;
  live inference, model downloads/pulls, GPU layers, and
  llama-server launches are host-verification items.
- No cloud provider has been called (no keys/network); request
  shapes and error sanitization are stub-proven only.
- Voice backends (whisper.cpp/Piper/espeak-ng/record) are
  detection/argv-proven with stub binaries; no real
  microphone/speaker has been exercised. Wake word:
  **NOT SUPPORTED** (by design — no continuous listening).
- Image attachments are sent only when the selected model's
  name advertises vision; PDF/binary contents are never sent.
- **Blockers C1/C2/H1–H3 from Phases 15–16 are unchanged.**
  Formal status remains **NOT READY**.

## Phase 18 update (Gaming & Entertainment)

Dayo Gaming Center implemented + 42 tests (328 total).
Honest limits:

- No gaming binary exists in the build sandbox (Steam,
  Wine, vulkaninfo, GameMode, MangoHud, controllers…):
  discovery/parsers/plans are fixture- and stub-proven;
  **no game has been launched, no Vulkan ICD exercised, no
  controller paired** — all host-verification items.
- The compat database starts empty by design; ProtonDB
  lookups are opt-in, cached, and labelled community data.
  Anti-cheat/DRM/kernel protections can block titles
  regardless of tiers.
- Steam/Proton payloads are never bundled (proprietary/
  upstream); Wine remains Phase 7 compat-owned. MangoHud/
  Gamescope availability depends on user sources.
- GUI compiled, never rendered (C2 class).
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 19 update (Maintenance & Recovery)

Dayo Maintenance Center implemented + 44 tests (372/372 total). Honest limits:

- No systemd bus, GRUB, pkexec, smartctl, coredumpctl or
  e2fsck exists in the build sandbox: timer firing,
  bootloader repair, SMART reads, filesystem checks and
  GUI rendering are **NOT TESTED** here — logic is
  fixture/stub-proven, live behaviour is a VM/host item.
- Recovery verification re-runs detection; a repair whose
  root cause persists reports `verified: false` rather
  than claiming success. Hardware failure is never
  "repaired" in software.
- Scheduled presets run only auto-safe tasks; admin tasks
  always need interactive confirmation + pkexec.
- The GRUB recovery snippet's entries appear after the
  next `update-grub` on the installed system; the shipped
  repair plan targets UEFI (BIOS note in BOOT-RECOVERY.md).
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 20 update (Developer Platform & SDK)

Dayo SDK implemented + 37 tests (409/409 total). Honest limits:

- No Qt6 headers/PyQt6 display, flatpak-builder, appimagetool
  or cargo in the build sandbox: C++ template compilation,
  Flatpak bundle builds, AppImage production, Rust builds
  and Workbench/GUI rendering are **NOT TESTED** here —
  templates/manifests are validated, DEB builds are real.
- No submission portal/accounts/review service exists;
  catalog listing is a documented maintainer-reviewed gate
  (`dayo validate` clean + human review). Nothing is
  auto-published; no signing keys are stored anywhere.
- Camera/microphone/bluetooth/location/background are
  declared-only permissions in SDK 1.0 (validator warns;
  no invented sandbox flags).
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 21 update (Cloud Ecosystem & Device Synchronization)

Dayo Cloud implemented + 38 tests (447/447 total). Honest limits:

- No Dayo-operated account/storage backend exists (by
  design, per brief): Dayo ID is an OIDC *client* for a
  user-configured issuer; device-registration delivery,
  S3/Google Drive/OneDrive providers are NOT IMPLEMENTED
  (documented contracts only).
- WebDAV tested against a local stub server; real
  Nextcloud/server interop NOT TESTED. Nextcloud works via
  its documented WebDAV URL.
- LAN sharing tested over loopback; cross-device LAN
  behaviour NOT TESTED (no second host in sandbox).
  PyQt6 absent: Cloud Manager GUI compiled, never rendered.
- Cloud backup uploads are NOT encrypted by Dayo
  (restic/borg not bundled); status says so plainly.
- Remote access is policy/audit only: no listener, no
  SSH/WireGuard session handling (tools absent);
  NOT TESTED end-to-end.
- ISO build/boot incl. dayo-cloud live-session behaviour
  NOT TESTED (no Docker/QEMU in sandbox).
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 22 update (Smart Home & IoT Integration)

Dayo Smart Home implemented + 37 tests (484/484 total). Honest limits:

- No physical hardware in the build sandbox (no HA instance,
  Mosquitto, Zigbee coordinator/device, Matter controller,
  Bluetooth adapter, second LAN host): protocol clients are
  proven against local stubs speaking real REST/WebSocket/
  MQTT/SSDP frames. Real interop = NOT TESTED.
- Matter/Thread: EXPERIMENTAL detection only; commissioning
  and control NOT IMPLEMENTED. HA automation CRUD NOT
  IMPLEMENTED (no stable HA REST API; use HA UI). Arbitrary
  BLE device control NOT IMPLEMENTED (manufacturer protocols).
- Zigbee2MQTT/Broker not bundled or auto-started; pairing
  guidance only — Dayo never pairs devices automatically.
- PyQt6 absent: Smart Home Center GUI compiled, never
  rendered. ISO build/boot NOT TESTED (no Docker/QEMU here).
- Optional deps (mosquitto/bluez/avahi-utils) detected and
  guided via App Center; never silently installed.
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 23 update (Accessibility & Inclusive Experience)

Dayo Accessibility implemented + 43 tests (527/527 total). Honest limits:

- Sandbox has no KDE session, Orca, speech engines, whisper,
  pactl, or key injectors: applies are proven at file/argv
  level (temp KDE dirs, fake runners, stub binaries). Live
  Plasma behaviour, Orca announcements, audible TTS/mic STT,
  OSK typing into real windows = NOT TESTED.
- AccessX keys (sticky/slow/bounce/mouse) and pointer
  settings are PARTIAL: written+verified in KDE files, but
  Wayland honouring varies by Plasma version/session.
- High-contrast apply needs a contrast look-and-feel package
  present (detection-driven; absent → honest refusal).
  Interface scale is Qt-apps/next-login scoped. Focus-ring
  width applies to Dayo apps only. Wallpaper luminance
  supports PPM/PGM only. Automatic captions NOT IMPLEMENTED
  (manual local dictation only). Screen flash usually
  unavailable (no KWin scripting bus detection in v1).
- OSK predictive text NOT IMPLEMENTED (deliberate privacy
  decision); login-screen OSK and Calamares installer theme
  changes NOT SUPPORTED in v1.
- **NOT READY carries over** (C1/C2/H1–H3 unchanged).


## Phase 24 update (Localization & Global Language Support)

Dayo Localization implemented + 69 tests (596/596 total expected). Honest limits:

- Sandbox has no KDE/display, msgfmt/xgettext, fc-list,
  setxkbmap, ibus or fcitx5: applies are proven at
  file/env level (temp HOME/KDE dirs, stdlib PO parser).
  Live Plasma/SDDM/Calamares rendering in any language,
  RTL widget mirroring, IME text entry (ja/zh/ko/ar),
  CJK/Arabic/Indic/emoji glyph rendering = NOT TESTED.
- Coverage is computed vs the 42-key English master:
  fil 100% *file* coverage still needs native-speaker
  review + live testing before any "fully supported"
  claim; es 64% / ar 60% partial; other registry
  languages have no pack (English fallback).
- Retrofitting catalog `tr()` into the ~15 pre-existing
  Dayo apps is inventoried PARTIAL (audit): the Language
  Center is fully catalog-driven; older apps keep their
  strings until migrated app-by-app. Visual keyboard
  layout preview NOT IMPLEMENTED in v1 (XKB codes edited
  textually; format previews cover date/number/currency).
- Timezone set needs a systemd bus (timedatectl): without
  it the preference persists and is reported honestly.
  Fonts are detected by family name; suggested packages
  install via App Center only.
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).


## Phase 25 update (Advanced Networking & Connectivity Center)

Dayo Network Center implemented + 65 tests (661/661 total). Honest limits:

- Sandbox has no nmcli/iw/wireless/VPN binaries or KDE:
  Wi-Fi association/scan, VPN tunnels, hotspot AP mode,
  advanced live applies and GUI rendering are
  IMPLEMENTED BUT NOT HARDWARE-TESTED (fake-runner argv/
  parser tested). Inventory, counters, loopback ping/TCP
  and the loopback speed-test server run live.
- Kill switch NOT IMPLEMENTED (reliable): NetworkManager
  has no native switch and Dayo will not strand users
  with egress-blocking rules; provider switch advised.
  Upload speed not measured (no trusted echo endpoint);
  traceroute/dig absent from ISO lists (detected +
  guided, tools in Suggests).
- DNS: NM owns resolv.conf (no systemd-resolved in ISO);
  DoT/DoH only where resolver/tooling supports it.
  Firewall changes remain Security Center's executor
  (pkexec) — live kernel applies NOT TESTED here.
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).


## Phase 26 update (Advanced File Management, Storage & Data Center)

Dayo File Manager & Storage Center implemented + 35 tests
(696/696 total). Honest limits:

- Sandbox lacks udisksctl/parted/mkfs/fsck/smartctl/nvme/7z/
  zstd/KDE: live mount/eject, format/fsck execution, SMART/
  NVMe readings, 7z archives and GUI rendering are
  IMPLEMENTED BUT NOT HARDWARE-TESTED (guard/parser/fake-runner
  tested; format/fsck are administrator-executed plans by
  design). Real filesystem operations, live + indexed search,
  statvfs/lsblk reporting, previews and archive safety are
  proven in temp dirs.
- Dolphin remains the shipped KDE file manager; Dayo Files
  complements it and shares the freedesktop Trash — no
  competing mount/index/backup service was introduced.
  Indexing is opt-in and metadata-only.
- Network locations store no credentials by construction;
  cloud/backup status is read from Phase 21/6 engines only.
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).


## Phase 27 update (Advanced System Monitoring, Diagnostics & Troubleshooting)

Dayo System Diagnostics Center implemented + 43 tests
(739/739 total). Honest limits:

- Sandbox has systemd binaries but no bus, no hwmon/
  thermal/battery/cpufreq, no PSI, no lspci/lsusb/sensors
  binaries (latter three ship in the ISO), no KDE:
  live service actions, boot timings, sensor readings,
  GPU inventory and GUI rendering are
  IMPLEMENTED BUT NOT HARDWARE-TESTED (argv builders,
  parsers, guards fake-runner/fixture proven). /proc
  readers, process tree/signals (spawned-child tested),
  journal parsing/grouping, health synthesis and report
  redaction run live.
- No monitoring daemon exists by design: monitoring is
  two-sample on demand; alerts evaluate when the app
  runs or via `alerts-check`. Health has no numeric
  score — overall is the worst verified status with
  unknowns listed.
- Crash handling delegates to Maintenance/systemd-coredump;
  no apport/abrt installed. PDF reports require a
  converter (pandoc/wkhtmltopdf/weasyprint) on the system.
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).

## Phase 28 update (Application Development Studio & Visual App Builder)

Dayo Development Studio implemented + 63 tests (sandbox:
no PyQt6/display/cmake/meson/cargo/flatpak-builder/
appimagetool/black/VS Code). Honest limits:

- GUI compiles only (never rendered here); canvas is a
  labelled preview, generated source is the deliverable
  (compile-proven). No bundled third-party IDE by design.
- .deb builds are real (dpkg-deb present); Flatpak/
  AppImage final binaries need tools absent here and are
  reported as manifest/staging only — never "published"
  or fake-signed.
- Extension *code execution* is NOT IMPLEMENTED in v1
  (manifests validated + stored only).
- AI LLM path delegates to Phase 17 only on explicit
  consent; local AST assistance is the default.
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).

## Phase 29 update (Virtualization, Containers & Sandbox)

Dayo Virtualization Center implemented + 89 tests
(891 total expected after regression). Honest limits:

- Build sandbox has no qemu/libvirt/podman/bubblewrap
  and no /dev/kvm: live VM boot, container runs and
  sandbox launches are NOT TESTED here (XML/argv/
  parsers/safety gates fixture-proven; capability
  detection runs for real and reports unavailable).
- Heavy runtimes are optional Recommends (App
  Center), not forced into the default ISO.
- VM wizard has no USB passthrough/shared-folder
  generation (virt-manager/XML for those); Windows
  guests Partial (own media/license), macOS
  Unsupported (licensing).
- **NOT READY carries over** (C1/C2/H1-H3 unchanged).

## Final Build update (boot-chain repair; ISO still BLOCKED)

The Final Build audit found and repaired three probable first-boot
breakers that unit tests had not caught: (1) the ISO used a
dracut/Fedora layout (`LiveOS/squashfs.img`, `rd.live.image`) while
the image ships Debian live-boot — now unified on
`live/filesystem.squashfs` + `boot=live components`; (2) the
`dracut` metapackage conflicted with `initramfs-tools` (required by
`live-boot-initramfs-tools`) — replaced; (3) the baked-in locked
`liveuser` could not autologin — live-config now creates
`liveuser` at boot in the overlay only (`user-setup` +
`username=liveuser`). The ISO verifier also had an off-by-one
ISO9660 name offset and no Rock Ridge `NM` handling; both fixed
and fixture-tested. Local regression: **891/891 PASS**.

Still true, unchanged: **no ISO has been built or boot-tested**
(this sandbox has no Docker/debootstrap/xorriso/QEMU and Debian
mirror egress fails; GitHub Actions is disabled account-side, so
the workflow has 0 runs). UEFI/BIOS boot, live desktop, Calamares
install, installed first boot, Secure Boot chain, and all GUI
rendering remain **NOT TESTED**. Exact capable-host steps:
`docs/DAYO-OS-FINAL-BUILD-REPORT.md` §5. Formal status:
**NOT READY**.

