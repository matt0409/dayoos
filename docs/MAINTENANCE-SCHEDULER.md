# Dayo Maintenance Scheduler

Scheduling uses real **systemd user timers**, generated
under `~/.config/systemd/user/` — so maintenance runs with
the Maintenance Center closed, and survives reboot whenever
the user session/systemd user instance runs.

## Presets and the tasks they may run

| Preset | Default time | Contents |
|---|---|---|
| daily | 03:00 | the auto-safe tasks enabled in config `tasks` |
| weekly | Sun 03:30 | same enabled set, weekly cadence |
| monthly | day 1, 04:00 | same enabled set, monthly cadence |

Default enabled set: `tmp-clean`, `app-cache-clean`,
`orphan-detect` (detect only — never removes),
`backup-verify`, `update-check`, `service-diagnostics`.
`temp-reclaim-report`, `fs-health-report` and
`startup-analysis` are auto-safe but off until enabled in
config. Cadence and task set are independent by design:
enable a task once, choose how often every preset runs it.

All presets ship **disabled**. Enable per preset in the
Scheduler tab or CLI. Admin tasks (`pkg-cache-clean`,
`log-retention`, `orphan-remove`) are manual-only by
design and are filtered out of scheduled runs even if a
config edit enables them.

```bash
dayo-maintenance schedule status
dayo-maintenance schedule enable weekly
dayo-maintenance schedule pause weekly     # stop timer, keep units
dayo-maintenance schedule resume weekly
dayo-maintenance schedule disable weekly   # remove units
dayo-maintenance run-scheduled weekly      # what the timer runs
```

Generated units are low-priority oneshots
(`Nice=10`, `IOSchedulingClass=idle`, `CPUWeight=10`,
`OnCalendar=…`, `RandomizedDelaySec=10min`,
`Persistent=true` — missed runs fire after wake/login).
Reference templates ship in
`/usr/share/dayoos/maintenance/systemd/`; per-user units
are rendered from config (`scheduler.daily_at`,
`weekly_day`/`weekly_at`, `monthly_day`/`monthly_at`).

Times come from `~/.config/dayoos/maintenance.json`:
change `daily_at` etc., then disable+enable the preset to
regenerate its timer.

## Previous / next runs and failures

`dayo-maintenance schedule status` parses
`systemctl --user list-timers` for last/next triggers.
Every scheduled execution appends to maintenance history
(`scheduled:<preset>` entries with per-task results); a
failing task is recorded and does not stop the remaining
tasks. Retry = the next scheduled fire, or run manually:
`dayo-maintenance run <task> --yes`.

## Headless note

User timers run inside the user's systemd instance. On a
system where the user rarely logs in, use
`loginctl enable-linger <user>` (manual, admin action —
Dayo never enables lingering silently) to run the instance
without a login session.

## Notifications

Scheduler results can notify via the desktop notification
system (categories backup_failed, update_failed,
low_storage, …), throttled per config
(`notifications.throttle_minutes`, default 720). Duplicates
inside the throttle window are suppressed.

## Limitations (honest)

- Timer firing, `Persistent=true` catch-up and lingering
  were **not executed in the build sandbox** (no systemd
  bus) — units are rendered and installable, and the
  preset runner itself is unit-tested with stub runners.
  First-boot validation on a real install/VM is pending
  (see PHASE19 report).
