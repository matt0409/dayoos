# Hardware Diagnostics

Backend: `dayo_diag/engine.hardware()` delegating to
Device Manager; GUI tab "Hardware"; CLI `hardware`.

## Sources (in the Dayo ISO)

- `lspci` (pciutils) via Device Manager's PCI inventory,
  with kernel driver binding shown where sysfs provides it.
- `lsusb` (usbutils) / sysfs USB for USB devices.
- `/sys/class/dmi/id` for vendor/product/board (readable
  unprivileged; absent on some VMs → unknown).
- `/sys/class/net` (Wi-Fi vs Ethernet via phy80211),
  `/sys/class/drm` outputs via Device Manager, ALSA cards,
  `/sys/class/power_supply` battery, input devices; GPU
  inventory via `dayo_devices.gpus()`.

`lshw`/`dmidecode`/`hwinfo` were evaluated and **not**
added to the ISO: dmidecode needs root for most fields,
and lspci/lsusb/sysfs cover the same inventory
unprivileged. Nothing here invents specifications — a
missing DMI string reads "unknown", a missing driver reads
as its absence with the module name when sysfs knows it.

## Errors and compatibility

PCI/USB vendor-name resolution and compatibility statuses
come from Device Manager's databases (Phase: devices) —
Diagnostics displays them; it does not maintain a second
database. Hardware-related errors are correlated in the
Log Center (kernel messages, driver probe failures).
