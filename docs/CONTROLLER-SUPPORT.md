# Controller Support on Dayo OS

## Detection

The Gaming Center inventories input devices from sysfs
(`/sys/class/input/event*/device`): names, vendor/product
IDs, `/dev/input/by-id` links, connection kind derived from
the sysfs path (USB/Bluetooth/unknown — never guessed
beyond the path), and battery capacity/status when the
kernel exposes it under `/sys/class/power_supply`.

Name-based vendor hints (Xbox/PlayStation/8BitDo/wheel…)
are labelled "matched by name" — they are heuristics, not
compatibility promises. **No specific hardware model is
claimed tested** until the host-verification sprint.

## Pairing & use

- **USB:** plug in; the device appears in the list.
- **Bluetooth:** Settings → Bluetooth pairing (or
  `bluetoothctl`); battery shows only if exposed.
- **Xbox wireless:** stock kernel driver covers basic
  play; xpadneo exists for feature completeness (rumble
  quirks) — Dayo does not install kernel modules
  automatically.
- **PlayStation:** Bluetooth/USB HID via the kernel;
  DualSense features depend on kernel support.

## Input testing

Dayo Gaming lists devices; testing is done with real tools
when installed: `jstest /dev/input/js0` (linuxconsole-
utils) or `evtest /dev/input/eventN`. The center reports
whether those tools exist and never simulates presses.

## Troubleshooting

No device listed? Check the cable/pairing, `lsusb`/
`bluetoothctl devices`, and `/dev/input/by-id`. Wrong
mapping? Steam Input (when using Steam) remaps per your
Steam profile — Dayo Gaming does not override it.
