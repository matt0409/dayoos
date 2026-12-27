# Temperature & Sensor Monitoring

Backend `dayo_diag/sensors.py`; GUI tab "Sensors"; CLI
`sensors`.

## Sources

1. **hwmon sysfs** (`/sys/class/hwmon/hwmon*`), as driven
   by lm-sensors kernel drivers: `temp*_input/label/crit`,
   `fan*_input`, `in*_input` — milli-units converted per
   the hwmon ABI, every reading carrying its source path.
2. **Thermal zones** (`/sys/class/thermal/thermal_zone*`):
   type, temperature, trip points.
3. **NVMe** temperatures via their hwmon entries when the
   driver exposes them.

The `sensors` CLI (lm-sensors userland, shipped in the
ISO) remains available in a terminal; Dayo reads the same
sysfs ABI directly so no extra daemon is needed.

## Thresholds — no universal numbers

A sensor warns at the configured `temp_warn_c` (default
80 °C) and goes critical at its own `*_crit` file when
present, else `temp_critical_c` (default 95 °C). Vendor
crit values always win over defaults. Throttling
indicators are inferred only from trip-point proximity,
labelled as such.

## Absence

VMs and many laptops-on-Linux expose little or nothing:
all sources empty ⇒ "no sensor readings exposed
(unknown)". Dayo never claims a temperature it did not
read, and GPU temperature appears only via GPU-vendor
interfaces that actually expose it.
