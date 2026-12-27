# SMART / NVMe Disk Health

Real readings only. When `smartctl` (smartmontools) or `nvme`
(nvme-cli) are present and the device supports them, Dayo
parses:

- overall-health verdict,
- temperature,
- power-on hours, power cycles,
- grown defect / reallocated / pending sectors,
- NVMe percentage-used and available spare,
- notable SMART attributes with raw values.

## Honesty rules

- **Unknown is unknown.** No tool, unsupported device, or
  permission failure ⇒ status `unknown` with the reason.
  Dayo never prints "healthy" without readings.
- SMART on USB bridges often fails (`please try ...`); that
  failure is reported verbatim, not masked.
- Virtual disks (VMs) usually expose no SMART — reported as
  unknown.
- Warnings are issued on verified failures: overall-health
  FAIL, reallocated/pending sectors > 0, temperature over
  vendor thresholds, NVMe spare < 10%.

## Tests

Read-only `smartctl -x`/`nvme smart-log` queries only.
Extended diagnostics (`smartctl -t short/long`) are **never**
run without explicit per-run consent, and destructive tests
are never offered. Running a self-test spins/reads the disk —
Dayo leaves that decision, and the command, to you in an
administrator terminal.
