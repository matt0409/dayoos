# Storage & Filesystem Diagnostics

Integration with Phase 26 (Storage Center). Diagnostics
reads; Storage Center acts.

## What is shown

- Volumes from Phase 26 `dayo_files.storage` (statvfs +
  `/proc/mounts`): capacity/used/free, fstype, read-only,
  low-space warnings (<10% or <1 GiB free).
- Disk health via Phase 26 `disks.disk_health`
  (smartctl/NVMe parsers): verdict, temperature,
  power-on hours, media errors, spare % — **unknown**
  when the tool/device doesn't answer, never "healthy".
- I/O rates from Performance Center diskstats (two-sample)
  in `monitor`.
- I/O errors and mount failures correlated via the Log
  Center (kernel + journal) and the health check's
  storage/filesystem checks (delivered by Maintenance).

## Safety rules (unchanged from Phase 26)

Diagnostics never formats, repairs, or repartitions.
Filesystem repair stays a guarded, typed-confirmation
plan in Storage Center executed by an administrator;
mount failures are reported with their journal evidence.
History of filesystem errors is the Log Center's grouped
view — there is no separate error database to drift.
