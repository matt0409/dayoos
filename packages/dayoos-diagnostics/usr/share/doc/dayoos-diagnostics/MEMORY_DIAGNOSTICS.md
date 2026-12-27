# Memory & Performance Diagnostics

Sources: `/proc/meminfo` (total/available/free/buffers/
cached/shmem/sreclaimable, swap totals), kernel PSI
(`/proc/pressure/memory`, some/full × avg10/60/300 +
total stall time), `/proc/vmstat` OOM counters, and the
process reader's RSS ranking. `vmstat`/`sensors` binaries
are not required — Dayo parses the kernel files directly;
Performance Center's `meminfo` parser is reused when
available.

## Interpretation

- **Utilization** = (total − available)/total — cache is
  not "used" memory; available is the honest number.
- **Pressure (PSI)**: `some.avg10` below ~2% is normal
  jitter; sustained double digits mean tasks stall on
  memory. Absent PSI (older/custom kernels) reads
  unknown, never zero.
- **OOM events**: `oom_kill` count since boot; a growing
  count means the kernel is killing processes — the
  Process Manager memory ranking identifies candidates.

## Safety

No destructive memory testing is performed on a running
system. `memtest86+`-style reboot tests are out of scope
for the Diagnostics Center: if you need one, boot it from
GRUB deliberately and read its results there — Dayo will
tell you the pressure/OOM evidence and stop there.
Trends come from saved health-check history (bounded),
not from a hidden sampler.
