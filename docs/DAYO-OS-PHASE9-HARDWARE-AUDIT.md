# Dayo OS Phase 9 — Hardware Compatibility Assessment (pre-implementation audit)

Date: 2026-12-27 · Scope: audit before any Phase 9 code changes.

## Repository / platform findings (verified from the tree)

- **Default base:** Debian 13 "trixie" (Ubuntu 26.04 "resolute" kept as a
  gated spike). Kernel in ISO: `linux-image-amd64` (Debian 13 → 6.12 series;
  Ubuntu list uses its own `linux-image-generic`). Architectures: amd64
  first (lists are amd64-named: `linux-image-amd64`, `amd64-microcode`,
  `grub-efi-amd64`); arm64 ISO path exists in `build-iso.sh` per earlier
  phases but the package lists are amd64-oriented — noted as a gap.
- **Debian components:** `main contrib nonfree nonfree-firmware`
  (`build/build.sh:33`); Ubuntu: `main restricted universe multiverse`.
  Firmware packages are therefore legitimate in both lists.
- **Firmware already shipped (both lists):** Debian `firmware-linux-free`,
  `firmware-misc-nonfree`, `firmware-amd/intel-graphics`, `firmware-intel-misc`,
  `firmware-iwlwifi`, `firmware-realtek`, `firmware-atheros`,
  `firmware-brcm80211`, `firmware-mediatek`, `firmware-nvidia-graphics`,
  `firmware-sof-signed`, `amd64-microcode`, `intel-microcode`,
  `wireless-regdb`, `fwupd`. Ubuntu: `linux-firmware` + the same
  `firmware-*` set. Wi-Fi/audio firmware is largely covered out of the box.
- **Hardware services already in the ISO:** NetworkManager +
  `network-manager-gnome` + `plasma-nm`; BlueZ + Blueman; PipeWire +
  `pipewire-pulse` + WirePlumber + `plasma-pa` + `pavucontrol`;
  `alsa-utils`; `fwupd` (firmware updates — the sanctioned LVFS path).
  Phase 8 App Center + Phase 7 compat already provide the package-manager
  transaction layer (locking, confirmation, polkit, history) that driver
  installation must reuse rather than duplicate.
- **Missing from both lists (Phase 9 additions, all `main`-component
  standard names):** `pciutils` (lspci), `usbutils` (lsusb),
  `smartmontools` (SMART), `lm-sensors` (sensors). These are detection
  tools; they add no proprietary payloads. NVIDIA proprietary drivers are
  deliberately **not** baked into the ISO (licensing/redistribution +
  wrong-driver risk); they become an opt-in, confirmed Driver Center
  install from the distribution archive instead.

## Detection mechanisms available on a stock Dayo install

| Data | Mechanism (no root needed) |
|---|---|
| PCI devices / drivers bound | `/sys/bus/pci/devices/*/vendor,device,class,driver` symlink |
| USB devices | `/sys/bus/usb/devices/*/idVendor,idProduct,product,manufacturer` |
| Network interfaces | `/sys/class/net/*` (driver, mac, operstate, speed, wireless) + NetworkManager `nmcli` |
| Storage | `/sys/block/*` (model, size, rotational, removable) + `lsblk` + `/proc/mounts`; SMART via `smartctl` |
| Input devices | `/proc/bus/input/devices` |
| Cameras | `/sys/class/video4linux/*` |
| Battery | `/sys/class/power_supply/*` |
| Temperatures/fans | `/sys/class/hwmon/*` |
| Audio | WirePlumber `wpctl`, PipeWire/Pulse `pactl`, `/proc/asound/cards` fallback |
| Bluetooth | `/sys/class/bluetooth` + `bluetoothctl` (BlueZ) |
| Printers/scanners | CUPS `lpstat`, SANE `scanimage -L` |
| CPU/memory | `/proc/cpuinfo`, `/proc/meminfo` (+ `lscpu` when present) |
| Kernel modules | `/proc/modules` |

## Privilege model (from Phases 6–8)

Read-only detection runs as the normal user. Mutations (driver
install/remove, Bluetooth power, SMART queries on some systems) require
explicit confirmation + polkit (`org.dayoos.devices.manage`), structured
argv execution, and reuse of the App Center transaction engine/history
where an APT/Flatpak operation is involved.

## Sandbox limitations (stated, not hidden)

The development sandbox is a container: no PCI devices, no USB devices,
no `/dev/dri`, and `lspci/lsusb/nmcli/bluetoothctl/wpctl/pactl/smartctl/
sensors/lsmod/glxinfo` are absent (only `lsblk`/`dmesg` exist). Phase 9
verification here is therefore: sysfs-first detection against synthetic
`/sys`/`/proc` trees + stubbed tools in unit tests, and graceful
"tool absent" reporting against the real sandbox. Real detection on
physical hardware and in VMs remains pending a capable host; no
compatibility claim in Phase 9 rests on sandbox evidence.

## Conclusion

Dayo already ships the right firmware and services; Phase 9 adds the
detection/management layer (`dayoos-devices`), the four missing
detection tools to both ISO lists, an evidence-based compatibility
database (seeded empty — statuses come from live detection or recorded
test evidence, never from model names), and a Driver Center that installs
only distribution-archive drivers through the existing confirmed
transaction path.
