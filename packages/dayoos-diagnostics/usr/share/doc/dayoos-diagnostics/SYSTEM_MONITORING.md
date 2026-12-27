# Real-Time System Monitoring

`dayo-diagnostics monitor [--window SECONDS]` takes two
samples over the window (default 1 s) — there is no daemon
and no background polling.

## CPU

Aggregate + per-core utilization from `/proc/stat` jiffies
(native per-core math), 1/5/15-min load averages, CPU model
and physical/logical counts from `/proc/cpuinfo`, and
per-CPU frequency (MHz) from cpufreq sysfs when the driver
exposes `scaling_cur_freq`; otherwise "not available".
Temperature comes from Sensors (hwmon/thermal) — never
guessed.

## Memory

Total/used/available/swap from `/proc/meminfo` (delegated
to Performance Center's parser when importable), PSI
pressure (`/proc/pressure/*`) when the kernel provides it,
kernel OOM-kill counters from `/proc/vmstat`, and the top
memory processes from the process reader.

## GPU

Inventory delegated to Device Manager (`dayo_devices.gpus`:
PCI class 03xx + DRM outputs). Utilization/VRAM/temperature
are shown only when the vendor tool/sysfs actually exposes
them (nvidia-smi/ROCm paths are capability-gated); absent
tools read unknown — Dayo never fabricates GPU numbers.

## Storage

Volumes (capacity/used/free) delegated to Phase 26
`dayo_files.storage` (statvfs), disk I/O rates via
Performance Center diskstats when importable, SMART health
via Phase 26 (unknown without smartctl). I/O errors surface
through the Log Center kernel/journal views.

## Network

Per-interface state from `/sys/class/net` (operstate,
carrier, speed, MTU, MAC, wireless presence), two-sample
up/down rates and error/drop deltas from `/proc/net/dev`.
Connection management itself stays in Network Center.

## Battery

`/sys/class/power_supply`: charge %, status, technology,
cycle count, energy/power/voltage where exposed. Estimated
remaining time is shown only if derivable from
energy_now/power_now on the same battery — otherwise
omitted rather than invented.
