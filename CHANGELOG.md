# Changelog

All notable changes to Dayo OS are documented here, following
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).
Dayo OS uses [Semantic Versioning](https://semver.org/):
`MAJOR.MINOR.PATCH` for releases, with the build channel
(development/testing/release-candidate/stable) recorded in the
release manifest — a development build is never labelled stable.

## [Unreleased]

### Status

- **Not released.** 1.0.0 "Aurora" is in preparation: components are
  implemented and unit-tested, but no ISO has yet been built and
  boot-tested on a capable host. See `docs/KNOWN-LIMITATIONS.md`
  and `docs/DAYO-OS-FINAL-BUILD-REPORT.md` before relying on
  any of this. No download artifacts exist yet.

### Fixed (Final Build — boot-chain repair, no new features)

- Unified the live-boot dialect on Debian `live-boot`/`live-config`:
  payload `live/filesystem.squashfs`, cmdline
  `boot=live components live-media-path=/live username=liveuser
  hostname=DAYOOS` (was dracut/Fedora `LiveOS/squashfs.img` +
  `rd.live.image`, which the shipped initramfs would not boot).
- Replaced the conflicting `dracut` metapackage with
  `initramfs-tools` and made `live-boot-initramfs-tools` explicit
  in both ISO package lists (SBOMs: trixie 130 / resolute 129).
- Live user is now created at boot by live-config (`user-setup` +
  `username=liveuser`) in the overlay only, instead of a locked
  account baked into the squashfs; remove-liveuser safeguard
  hardened. ISO verifier fixed (ISO9660 name offsets + Rock Ridge
  `NM` names). `build.sh` fails loudly if a Dayo meta-package
  `.deb` fails to build. Full local regression: 891/891 PASS.
  ISO generation remains BLOCKED in the audit sandbox / disabled
  Actions — see `docs/DAYO-OS-FINAL-BUILD-REPORT.md`.

### Added (Phase 29 — Virtualization, Containers & Sandbox Environment)

- Virtualization layer (`dayoos-virtual`): `dayo-virt` CLI +
  Dayo Virtualization Center GUI. Capability detection (CPU
  flags, /dev/kvm, libvirt probe, firmware, tools, host
  resources) drives honest verdicts. VMs: libvirt XML
  generation + sidecar specs, virsh lifecycle, snapshots,
  resource headroom warnings, disk-retaining deletes. Guest
  registry with honest compatibility grades (Windows Partial
  with licensing notes, macOS Unsupported). Containers:
  Podman-first rootless specs with secret/exposure gates;
  images with pull-time digest records + verify. Sandbox:
  Bubblewrap profiles (home hidden, env scrubbed), Firejail
  fallback, disposable tmpfs sessions. Networks NAT/isolated/
  bridged (confirmation-gated). Disks via qemu-img. Monitoring
  delegates host metrics to Phase 27 with unavailable-honesty.
  Backups delegate to Phase 6 with verified manifests. Studio
  dev-environment export; local AI explanations with
  consent-gated Phase 17 delegation. 89 tests; ISO lists
  128/127; heavy runtimes stay optional Recommends.

### Added (Phase 28 — Application Development Studio & Visual App Builder)

- Development Studio (`dayoos-studio`): `dayo-studio` CLI +
  Dayo Development Studio GUI over the Phase 20 SDK (never
  duplicating it): 12 SDK templates + 3 visual templates,
  versioned `design.json` designer whose generated
  `src/ui_*.py` is manual-edit protected (checksum sidecar,
  preserved USER block, .bak on forced regeneration;
  `src/main.py` never regenerated), confined editor with
  diagnostics/outline/search/honest formatting, delegated
  build/test/run (unprivileged, supervised, headless-honest),
  validation + real dpkg-deb `.deb` builds (Flatpak/AppImage
  staged/validated only), SPDX SBOM, dependency/permission
  inspection, safe git (confirmations, token refusal, no push),
  declarative extension manifests (install reviewed; no code
  executed in v1), local AST AI assistance with consent-gated
  Phase 17 delegation. 63 tests; ISO lists 127/126.

### Added (Phase 27 — Advanced System Monitoring, Diagnostics & Troubleshooting)

- Diagnostics layer (`dayoos-diagnostics`): `dayo-diagnostics`
  CLI + System Diagnostics Center GUI synthesizing live
  /proc, /sys and systemd data with Phase 19/20/25/26
  engines (no monitoring daemon, no competing crash
  handler, no numeric health score from missing data).
  Dashboard areas report normal/warning/critical/unknown/
  not_supported with evidence; real-time CPU (aggregate +
  per-core), memory (+PSI/OOM), storage, network rates and
  battery from kernel interfaces; process manager with
  tree/details and protected signal actions (PID 1/kernel/
  own refused, KILL needs force); systemd service manager
  over structured systemctl argv with critical-unit
  warnings; log center (journal/dmesg//var/log) with
  severity derivation, error grouping and redaction; boot
  diagnostics via systemd-analyze parsers + journal
  fallback; hardware inventory via Device Manager and
  sensors via hwmon/thermal/NVMe (unknown when absent);
  crash analysis delegating to Maintenance coredump
  readers; health check reusing Maintenance checks plus
  PSI/sensor/journal natives with saved bounded history;
  redacted TXT/JSON/HTML(+PDF-if-converter) reports with
  preview-first export; deduped alerts via Maintenance
  notify; AI intents separating verified facts from
  possible causes (read-only). Live bus/sensor/hardware
  paths are IMPLEMENTED BUT NOT HARDWARE-TESTED (sandbox
  has no systemd bus/sensors/KDE); /proc readers, parsers,
  guards and redaction proven (43 tests).
- ISO: `dayoos-diagnostics` added to both package lists
  (SBOM trixie 126 / resolute 125 components).

### Added (Phase 26 — Advanced File Management, Storage & Data Center)

- Files layer (`dayoos-files`): `dayo-files` CLI + Dayo File
  Manager + Storage Center GUIs over the real filesystem
  (Dolphin remains the shipped KDE file manager; Dayo shares
  its XDG places and freedesktop Trash). Native browse with
  copy/cut/paste, rename, duplicate, create, trash/restore;
  copy/move never overwrite silently; permanent deletion is
  guarded (refuses `/`, home, system paths). Live search
  (name/ext/type/date/size + text content) and an opt-in,
  metadata-only SQLite index (off by default, no daemon,
  sensitive dirs always excluded). Storage Center reads
  statvfs volumes, /proc/mounts and lsblk devices (HDD/SATA/
  NVMe/USB/SD/network as reported, nothing simulated);
  analyzer with SHA-256 duplicate detection; preview-first
  cleanup (never auto-deletes personal documents); safe
  ZIP/TAR/7z archives with traversal/link/device rejection
  and never-execute extraction; capped stdlib previews
  (image headers, text, PDF heuristic, audio/video
  metadata); permissions via native APIs with system-path
  protection; SMART/NVMe health only where tools report it
  (unknown, never "healthy"); udisks mount/unmount/eject
  and guarded format/fsck plans with exact-device typed
  confirmation (system/mounted targets refused);
  credential-free saved network locations (SMB/NFS/SFTP/
  WebDAV passwords rejected at save); backup visibility
  delegated to Phase 6 manifests and cloud status to
  Phase 21 (no competing engines); AI intents over real
  filesystem data (read-only + confirmed actions only).
  Live mount/format/fsck/SMART/7z paths are
  IMPLEMENTED BUT NOT HARDWARE-TESTED (sandbox lacks those
  tools); filesystem ops/search/index/archives proven in
  temp dirs (35 tests).
- ISO: `dayoos-files` added to both package lists
  (SBOM trixie 125 / resolute 124 components).

### Added (Phase 25 — Advanced Networking & Connectivity Center)

- Network Center (`dayoos-network`): `dayo-net` CLI + GUI over
  NetworkManager via structured `nmcli` argv (ISO's single
  connection manager; no systemd-networkd/UFW/firewalld
  introduced, plasma-nm stays the panel applet). Wi-Fi
  scan/connect/saved/forget/radio with secrets kept in NM
  only (never displayed/logged by Dayo), Ethernet DHCP/static
  with strict validation + backup/rollback, per-connection
  DNS (NM owns resolv.conf; no hardcoded provider), firewall
  status/rules delegated to Security Center's single
  nftables executor, VPN detection/profiles/import (no
  provider bundled, no anonymity claim, kill switch honestly
  NOT IMPLEMENTED reliable), system+per-connection proxy
  (no stored credentials), live /proc-counter monitoring
  (caller-sampled, no daemon), diagnostics toolkit
  (ping/traceroute-when-present/DNS/TCP/HTTP/MTU/routes with
  validated argv + timeouts), opt-in speed test to a
  user-chosen server, capability-gated hotspot, advanced
  VLAN/bridge/bond/MTU/static-route operations with backups
  and rollback, connection history/audit, and AI intents
  (detected-vs-possible-cause diagnosis; no arbitrary shell,
  no polkit bypass). Live Wi-Fi/VPN/hotspot/applies are
  IMPLEMENTED BUT NOT HARDWARE-TESTED (sandbox has no
  nmcli/wireless); inventory/monitor/loopback diagnostics
  proven live.
- ISO: `dayoos-network` added to both package lists
  (SBOM trixie 124 / resolute 123 components).

### Added (Phase 24 — Localization & Global Language Support)

- Localization layer (`dayoos-localization`): Dayo Language
  Center GUI + `dayo-lang` CLI over the `dayo_i18n` engine —
  display-language priority chain with English always as
  fallback, region-independent date/time/number/currency/
  measurement formats (incl. Indian grouping, Buddhist year,
  Arabic-Indic digits), XKB keyboard layouts via KWin,
  IBus/Fcitx5 env selection (no IME bundled), IANA timezone
  via tzdb/timedatectl, font/script readiness detection,
  SHA-256-verified language packs with manifest-scoped
  removal, centralized PO catalogs with stdlib parser and
  CLDR plurals (en master 42 keys; fil 100% file coverage
  pending native review, es 64%, ar 60% — computed, no
  language claimed fully supported), RTL direction/icons/
  bidi helpers, contribution validation tooling, and
  multilingual AI intents (read-only explanations; no
  private text sent anywhere by localization code).
  Changes apply per-user (Plasma env + KDE Translations +
  KWin Xkb) with read-back verification. Live Plasma/
  SDDM/Calamares rendering, IME text entry and glyph
  rendering NOT TESTED (sandbox has no display/IME/fonts
  tooling); retrofitting pre-existing Dayo apps is
  inventoried PARTIAL (see audit).
- ISO: `dayoos-localization` added to both package lists
  (SBOM trixie 123 / resolute 122 components).

### Added (Phase 23 — Accessibility & Inclusive Experience)

- Accessibility layer (`dayoos-accessibility`): real KDE-backed
  settings with read-back verification + undo snapshots (text/
  interface scale, high contrast via detected look-and-feel,
  cursor, color inversion/color-vision correction, reduced
  motion/transparency, AccessX keys, repeat/pointer — latter
  labelled PARTIAL), Orca screen-reader enable/autostart
  management, local TTS (Piper/eSpeak-NG/Speech Dispatcher)
  with manifest-scoped voice install/remove, local whisper
  dictation (explicit mic action, recordings deleted by
  default, transcripts never logged), hearing levers (pactl
  mono/balance/volume, visual alerts), native on-screen
  keyboard (ydotool/wtype/xdotool, labelled clipboard
  fallback, no predictive text by design), validated
  profiles with strict import, confirmation-gated AI intents,
  Accessibility Center GUI + `dayo-access` CLI. Stock
  defaults; nothing auto-starts. Live Plasma/Orca/hardware
  behaviour NOT TESTED (sandbox has none of the tools).
- ISO: `dayoos-accessibility` added to both package lists
  (SBOM trixie 122 / resolute 121 components).

### Added (Phase 22 — Smart Home & IoT Integration)

- Optional smart-home layer (`dayoos-smarthome`): Home Assistant
  REST + WebSocket clients (user-configured instance, bearer
  token in Secret Service/memory only), minimal MQTT 3.1.1
  client (TLS verification, publish allowlist, HA discovery
  parsing), safety classifier gating locks/covers/cameras/
  climate (confirmation-required; cameras blocked without an
  explicit grant), automations/scenes via HA's engine,
  Zigbee2MQTT bridge parsing + coordinator detection (pairing
  guidance only), EXPERIMENTAL Matter/Thread detection,
  Bluetooth via Phase 9, permission-gated SSDP/mDNS discovery,
  rule-based AI intents over real inventory, Smart Home Center
  GUI + `dayo-home` CLI. All off by default; no listener, no
  background service, no simulated devices shown as real.
- ISO: `dayoos-smarthome` added to both package lists (SBOM
  trixie 121 / resolute 120 components).

### Added (Phase 21 — Cloud Ecosystem & Device Synchronization)

- Optional cloud layer (`dayoos-cloud`): Dayo ID OIDC client
  (discovery, Authorization Code + PKCE S256, userinfo,
  revocation; Secret-Service or memory-only tokens; no
  Dayo-operated backend exists or is implied), local device
  registry, LocalFolder + WebDAV providers (S3/Google/
  OneDrive documented, not implemented), three-way file-sync
  engine with preserved conflicts + offline queue, settings
  sync (preview → confirm → backup → apply), Phase 6
  verification-gated cloud backup upload, paired LAN sharing
  (discovery, 6-digit codes, SHA-256 verification, path
  sanitisation), clipboard sensitive-content classifier,
  policy-first remote access (off, audited, no listener),
  Dayo Cloud Manager GUI. Everything off/unconfigured by
  default; OS fully functional offline.
- ISO: `dayoos-cloud` added to both package lists (SBOM
  trixie 120 / resolute 119 components).

### Added (Phase 17 — Dayo AI)

- Native AI assistant (`dayoos-ai`): chat window + settings
  center, offline Dayo OS guide answering with live Device
  Manager/Update Center data, local Ollama/llama.cpp support
  with hardware-sized model recommendations and consented
  installs, opt-in cloud providers (OpenAI, Gemini, Anthropic,
  OpenRouter) with Secret-Service/0600 credential storage,
  allowlisted confirmation-gated system actions with audit
  log, untrusted-safe file attachments, and push-to-talk
  voice (whisper.cpp/Piper/espeak-ng detection). Cloud and
  voice are off by default; wake word is not supported.
  Live model/voice/desktop verification pending a capable
  host — see `docs/DAYO-OS-PHASE17-REPORT.md`.

### Added (Phase 18 — Gaming & Entertainment)

- Dayo Gaming Center (`dayoos-gaming`): native game library
  from Steam manifests/desktop launchers/custom entries,
  compatibility database with fixed labels and ProtonDB
  community-data provenance (opt-in, cached, labelled),
  Steam/Wine/Proton/Lutris/Heroic/Bottles detection and
  install guidance (proprietary runtimes never bundled),
  Vulkan/GPU/controller analysis via Phase 9/13 engines,
  GameMode/MangoHud/Gamescope/vkBasalt launch plans,
  reversible Gaming Mode, read-only network diagnostics,
  entertainment players/media scan/playlists, and LAN
  streaming status with safety warnings. No fabricated
  games, ratings, FPS or hardware claims; live gaming
  verification pending a capable host — see
  `docs/DAYO-OS-PHASE18-REPORT.md`.

## [1.0.0] "Aurora" — in development, unreleased

Base: Debian 13 "trixie" (Ubuntu 26.04 spike gated on VM evidence).
Desktop: KDE Plasma / SDDM. Architectures: amd64 (primary),
arm64 (experimental).

### Added

- Native ISO build pipeline: debootstrap + squashfs + xorriso
  hybrid ISO, signed shim pool, EFI + El Torito boot, branded
  GRUB/Plymouth/wallpaper, per-build release manifest + SHA-256
  (Phase 12).
- Dayo Backup & Recovery: rsync/Borg backups, schedules with
  retention, encrypted archives, recovery boot entry (Phase 6).
- Compatibility runtimes detection: Wine/Proton, Waydroid,
  experimental Darling — detected and guided, never modified or
  bundled with proprietary payloads (Phase 7).
- Universal App Center: real apt/Flatpak source inventory and
  confirmed, authenticated transactions (Phase 8).
- Device Manager & Driver Center: sysfs-first hardware inventory,
  environment-aware driver guidance (Phase 9).
- Native installer safety layer over Calamares: preflight checks,
  explicit confirmation, ext4/btrfs only, missing-unpackfs fix
  (Phase 10).
- Update Center: archive-classified security updates, package
  center with removal protection, deduped notifications,
  marker-gated automatic security updates (Phase 11).
- Performance Center: live measured CPU/RAM/GPU/storage/network/
  thermal/battery monitoring, protected startup management,
  power profiles, reversible optimizations, benchmarks (Phase 13).
- Security Center: nftables firewall with lockout-safe rollback,
  ClamAV on-demand scanning + quarantine, Flatpak permission
  controls, LUKS/Secure Boot/integrity reporting, transparent
  no-score assessment (Phase 14).
- Release engineering: centralized build config, ISO structural
  verifier, QEMU boot-test harness, SPDX SBOM generation, release
  signing helper (Phases 12, 15–16).
- System integration QA: 224 automated tests incl. cross-component
  contracts; packaging consistency enforced by tests (Phase 15).

- Long-term support, maintenance & automatic recovery (Phase 19):
  Dayo Maintenance Center + `dayo-maintenance` — 15-check measured
  health (statuses only, no score), 12 planned/confirmed maintenance
  tasks with pkexec admin allowlist, guided recovery with recovery
  points and re-detect verification, GRUB boot inspection + recovery
  snippet (ISO hook 100), diagnostics center with redacted exports,
  crash reporting, support lifecycle facts, kernel/storage
  inventories, real systemd-user-timer scheduler, throttled
  notifications; reuses Phases 6/9/11/13/14/17 engines.
- Developer platform & SDK (Phase 20): `dayo` CLI + `dayo_sdk` library
  (real system-info/notification/settings/file APIs), AppStream
  metainfo generation/validation as the canonical manifest, permission
  model with deny-list linting mapped to Flatpak sandbox args, real
  DEB packaging via dpkg-deb (+ Flatpak manifest / AppImage metadata),
  12 official templates, Developer Workbench GUI, environment doctor;
  Qt 6 framework, Python primary, C++/Rust experimental templates.
[Unreleased]: https://github.com/matt0409/dayoos/compare/v1.0.0...HEAD
