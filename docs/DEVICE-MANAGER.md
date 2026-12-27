# Dayo Device Manager — User Guide

`dayo-device-manager` (GUI) / `dayo-devices` (CLI) is Dayo OS's hardware
center: detection, driver management and read-only diagnostics over the
real Linux interfaces — sysfs, `/proc`, NetworkManager, BlueZ, PipeWire
(WirePlumber/PulseAudio compat), CUPS, SANE and SMART. It never runs as
root for detection, never invents hardware, and reports absent tools or
devices as absent.

## Tabs / commands

- **Overview / `overview`** — kernel, CPU, memory, device counts.
- **Graphics / `gpus`, `nvidia`** — each display controller from PCI
  (vendor/device ids, active kernel driver), the active GL renderer
  when `glxinfo` is present, connected outputs with current mode from
  DRM sysfs. AMD/Intel run on in-kernel drivers + Mesa from the archive.
- **Processor & Memory / `cpu`, `memory`, `modules`** — `/proc/cpuinfo`,
  `/proc/meminfo`, loaded modules from `/proc/modules`.
- **Storage / `storage`** — model, capacity, transport, removable flag,
  mountpoints (from `/proc/mounts`), SMART health/temperature/power-on
  hours via `smartctl` when installed (some devices need root for
  SMART; that is reported, not hidden). Dayo never formats/partitions.
- **Network & Wi-Fi / `network`, `wifi`, `missing-firmware`** —
  interfaces with bound driver, MAC, link state/speed, NetworkManager
  state; Wi-Fi radio state via `nmcli`. Saved Wi-Fi passwords are never
  read or shown. PCI network/display/multimedia devices with *no*
  driver bound are listed as missing-firmware/driver candidates with
  the exact diagnostic commands to run.
- **Bluetooth / `bluetooth …`** — adapter presence (sysfs + BlueZ),
  known devices, power on/off and timed discovery scans. Pairing itself
  is done with the desktop's Bluetooth settings/`bluetoothctl` after
  the Device Manager shows what is present; scans here never pair.
- **Audio / `audio …`** — PipeWire sinks/sources and defaults (via
  `pactl`, WirePlumber detection), set-default, volume/mute, a 1-second
  generated test tone, and a microphone capture test that verifies
  non-empty audio and deletes it immediately (content is never kept or
  analyzed).
- **USB & Input / `usb`, `input`, `cameras`, `printers`, `scanners`** —
  USB vendor/product ids, manufacturer, serial, bound drivers; input
  devices from `/proc/bus/input/devices`; V4L2 cameras; CUPS printers;
  SANE scanners.
- **Driver Center / `drivers …`** — loaded modules, installed driver
  packages (dpkg), missing-firmware candidates, `fwupd` availability,
  and distribution-archive NVIDIA options with candidate versions.
  Install/remove delegate to the Dayo App Center transaction engine:
  explicit confirmation, administrator authentication (polkit/pkexec),
  one transaction at a time, recorded history.
- **Diagnostics / `diagnostics`** — one read-only JSON/text report:
  CPU, memory, GPUs, storage/SMART, network, audio, Bluetooth,
  batteries (capacity + health vs design capacity, cycle count),
  sensors (hwmon temperatures/fans), kernel-log error scan when
  readable. No stress tests are ever run.

## Graphics drivers & recovery

- **NVIDIA:** the panel shows whether the proprietary `nvidia` module
  or open-source `nouveau` is bound, which `nvidia-driver-*` packages
  the archive offers, and what is installed. Installing is always a
  separate confirmed, authenticated action — never automatic.
- **If the display fails after a driver change:** boot GRUB → `e` →
  add `nomodeset` → Ctrl+X (basic display for that session), then use
  the Driver Center to remove/reinstall packages and reboot. The full
  text-console fallback (`apt-get remove --purge`, `dkms autoinstall`)
  is printed by `dayo-devices recovery` and the Graphics tab button.
- Dayo never installs Windows drivers into the Linux kernel.

## Compatibility statuses (evidence-based)

`Fully Supported · Supported · Partially Supported · Experimental ·
Unsupported · Not Tested`. Two sources, in precedence order:

1. **Compatibility database** (`/usr/share/dayoos/devices/compatibility.json`,
   plus your own records in `~/.local/share/dayoos/devices/compatibility.json`).
   The shipped database starts **empty by design** — an entry is added
   only with evidence of actual detection/testing. *Fully Supported*
   additionally requires substantive evidence text.
2. **Live inference** when no record exists: a bound kernel driver →
   *Supported* ("driver X is bound, live detection"); no driver →
   *Not Tested* with the reason shown.

A manufacturer or model name alone never produces *Fully Supported*.
Record your own verified results with:

```
dayo-devices compat record --kind pci --id 1002:73df \
  --status Supported --evidence "Booted live ISO on <machine>; display native res, amdgpu bound, GL OK"
```

## Safety model

- Detection is unprivileged; the GUI never runs as root.
- Bluetooth power/scan, audio changes/tests and driver operations
  require explicit confirmation; driver packages additionally require
  administrator authentication (`org.dayoos.devices.manage`).
- All commands are structured argv after identifier validation; driver
  packages come only from the configured distribution archives
  (HTTPS/signed via APT) — never from random websites.
- The microphone test deletes its recording immediately; network
  credentials are never read, logged or displayed.

## CLI quick reference

```
dayo-devices overview|pci|gpus|nvidia|recovery|cpu|memory|modules
dayo-devices storage|network|wifi|missing-firmware
dayo-devices bluetooth status|devices|power [--on]|scan [--seconds N] [--yes]
dayo-devices audio status|set-default --kind sink|source --target NAME \
  [--yes] | volume --percent N [--mute|--unmute] [--yes] \
  | test-output [--yes] | test-mic [--seconds N] [--yes]
dayo-devices usb|input|cameras|printers|scanners|battery|sensors
dayo-devices drivers overview|install --package P [--yes]|remove --package P [--yes]
dayo-devices compat list|record --kind pci|usb --id VVVV:DDDD --status S --evidence "..."
dayo-devices diagnostics [--json]
sudo dayo-devices drivers install --package nvidia-driver-550   # or pkexec dayo-devices …
```

## Known limitations (v1)

- Verification so far: unit tests against synthetic sysfs/proc trees +
  stub tools (20/20), plus CLI smoke on the development container.
  Physical-hardware and VM detection, real driver installs and GUI
  runtime need a capable host — see the Phase 9 report. No
  compatibility claim rests on container evidence.
- Bluetooth pairing trusts flow is delegated to the desktop Bluetooth
  settings/`bluetoothctl`; the Device Manager handles presence,
  power, discovery and device listing.
- SMART on some USB bridges requires privileges or `-d` device types;
  unavailable SMART is reported as such.
