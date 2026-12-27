# Crash & Error Analysis

Backend `dayo_diag/crash.py`; shown in the Log Center tab;
CLI `crashes`.

## Mechanism (base system, not a new handler)

Dayo uses **systemd-coredump** (the Debian/KDE base
mechanism) as read by Maintenance Center's crash module
(`coredumpctl` listing + journal crash entries). Apport
(Ubuntu-specific) and ABRT (Fedora-specific) were
evaluated and rejected: installing a competing crash
handler on a Debian base would duplicate infrastructure.
`collect()` is delegated to `dayo_maint.crash` when
importable; the local fallback scans journal crash
patterns and lists `/var/crash`.

## Analysis

Entries are categorized — `segfault`, `abort`,
`oom-kill`, `service-fail`, `kernel-panic`, `other` —
grouped by program and category, each with a safe
troubleshooting suggestion (reproduce + update for
segfaults, memory ranking for OOM kills, unit logs for
service failures…). Boot failure history lives in Boot
Diagnostics; application failure history here.

## Privacy

Coredumps can contain sensitive memory. Dayo lists
metadata only (program, time, category), never opens or
uploads dumps, and any report you export is redacted and
preview-first. Sharing needs your explicit act.
