# Diagnostics Troubleshooting

## "Services/boot show unknown"

`systemctl` needs the systemd bus. In containers/chroots
there is none — reads report the bus error verbatim. On a
booted Dayo system they resolve. Builders still produce
exact argv (see `service-act` plans in tests).

## "Temperatures/fans: no readings"

Normal on VMs and on hardware whose drivers don't expose
hwmon. Check `sensors` in a terminal (lm-sensors ships in
the ISO); if the kernel exposes nothing, Diagnostics
correctly says unknown — install nothing to fix a
non-existent sensor.

## "GPU unknown"

Device Manager inventory returned nothing (VM without
GPU passthrough, or lspci absent in this environment).
On hardware, `dayo-devices` lists PCI GPUs + drivers;
thermal/utilization still depend on vendor tools.

## "Journal shows few/no entries"

journalctl visibility follows group membership
(`adm`, `systemd-journal`). The hint line is shown by
journalctl itself; Diagnostics never fakes broader
access. `/var/log` tails and `dmesg` remain fallbacks.

## "Memory pressure unknown"

PSI needs kernel CONFIG_PSI (present on Dayo's kernel,
absent in some sandboxes/custom kernels). meminfo
utilization + OOM counters still work.

## "Signal refused: permission"

Correct behavior for other users'/root processes. Use
polkit-mediated tools or an administrator terminal; Dayo
Diagnostics does not escalate silently. PID 1, kernel
threads and itself are refused by design.

## "Report PDF not supported"

No converter (pandoc/wkhtmltopdf/weasyprint) on PATH.
Export HTML and print to PDF, or install pandoc via App
Center. TXT/JSON/HTML always work.

## Audit trail

`dayo-diagnostics history` shows signals, service
actions, health scans, alerts and exports (no contents,
no secrets). Config: `~/.config/dayoos/diagnostics.json`.
