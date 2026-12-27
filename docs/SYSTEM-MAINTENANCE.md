# Dayo Automated Maintenance Engine

`dayo-maintenance` runs measured, confirmable maintenance
tasks. Every task produces a **plan first** — what would
happen, measured against the real system — and only then
executes, after confirmation. Results (including measured
reclaimed bytes) are written to history.

## CLI

```bash
dayo-maintenance tasks                 # list tasks
dayo-maintenance plan tmp-clean        # measure, change nothing
dayo-maintenance run app-cache-clean --yes
dayo-maintenance run pkg-cache-clean --yes   # admin: via pkexec
dayo-maintenance run tmp-clean --dry-run     # plan only
dayo-maintenance reclaim               # measured reclaimable space
dayo-maintenance history
```

Exit code `3` means "refused: confirmation or administrator
rights required". Admin tasks run as
`pkexec /usr/bin/dayo-maintenance __admin-run <task>` under
polkit policy `org.dayoos.maintenance.run-admin-task`; the
admin entry point accepts only allowlisted task ids.

## The 12 tasks

| Task | Kind | What it does |
|---|---|---|
| `pkg-cache-clean` | admin, manual | `apt-get autoclean` (planned with `--dry-run` first) |
| `tmp-clean` | user, auto-safe | deletes `/tmp` files older than `cleanup.tmp_min_age_days` (7) |
| `app-cache-clean` | user, auto-safe | deletes `~/.cache` files older than `cleanup.cache_min_age_days` (30) |
| `log-retention` | admin, manual | `journalctl --vacuum-time <cleanup.journal_keep_days>d` |
| `orphan-detect` | user, auto-safe | `apt-get -s autoremove` simulation; lists orphans, removes nothing |
| `orphan-remove` | admin, manual | `apt-get autoremove -y` after the orphan list was shown |
| `temp-reclaim-report` | user, auto-safe | measured report only; deletes nothing |
| `backup-verify` | user, auto-safe | SHA-256 verify newest backup per destination |
| `update-check` | user, auto-safe | reads Update Center state (pending security updates) |
| `service-diagnostics` | user, auto-safe | `systemctl --failed` listing |
| `startup-analysis` | user, auto-safe | Performance Center boot analysis |
| `fs-health-report` | user, auto-safe | mount/usage/readonly report (read-only) |

`auto-safe` tasks may run from the scheduler. Admin tasks
never run automatically.

## Safety rules (enforced in code)

- Personal documents are never touched: temp/cache tasks
  only delete by age inside `/tmp` and `~/.cache`.
- Orphan removal is two-step: detect (dry-run list) →
  separate confirmed removal. The scheduled preset only
  detects.
- Packages are never removed without validation (the
  simulation list) and explicit approval.
- Scheduled tasks run low-priority (`Nice=10`,
  `IOSchedulingClass=idle`, `CPUWeight=10`) and one failing
  task does not stop the rest of the preset.
- Admin runs are logged to
  `/var/lib/dayoos-maintenance/history.jsonl`; user runs to
  the data-home `maintenance-history.jsonl` — merged in
  `dayo-maintenance history`.

## Configuration

`~/.config/dayoos/maintenance.json`: `tasks` (per-task
scheduled on/off, admin tasks off by default), `cleanup`
(ages above), `thresholds`, `notifications`, `scheduler`,
`backup_destinations`. See MAINTENANCE-SCHEDULER.md and
SYSTEM-HEALTH-CENTER.md.

## Limitations

- `apt-get autoclean --dry-run` output parsing gives the
  archive count; exact reclaimable bytes for the package
  cache are reported by apt itself during the admin run.
- Journal vacuum needs admin rights; the user journal can
  also be vacuumed from a terminal:
  `journalctl --user --vacuum-time=30d`.
