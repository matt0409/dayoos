# Boot & Startup Diagnostics

Backend `dayo_diag/boot.py`; GUI tab "Boot"; CLI `boot`,
`blame`, `boots`.

## Measurements (real data only)

Primary: `systemd-analyze` —

- `time`: total/kernel/userspace (+ firmware/loader when
  systemd reports them),
- `blame`: per-service startup durations, sorted, with
  slow services (≥30 s) flagged,
- `critical-chain`: the unit chain on the critical path.

Fallback: `journalctl --list-boots` boot windows plus
`/proc/uptime` and the `btime` boot epoch — uptime-only
with an explicit note when no timing source exists.

## Interpretation

The report lists measured durations and the slow-service
ranking, then **safe recommendations**: inspect the named
unit (`systemctl status`), check whether it is needed at
boot, and only then consider masking/disabling yourself —
Dayo never disables startup services automatically and
never touches the boot chain.

Boot-to-boot comparison uses the journal boot list
(first/last timestamps per boot ID); when
`systemd-analyze time` history is unavailable, Dayo says
so instead of fabricating a trend.
