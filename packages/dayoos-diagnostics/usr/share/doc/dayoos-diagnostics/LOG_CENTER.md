# Log Center

Backend `dayo_diag/logs.py`; GUI tab "Logs & Crashes";
CLI `logs`, `kernel-log`, `log-files`, `log-tail`,
`log-groups`.

## Sources

- **systemd journal** via `journalctl --output=short-iso`
  with `-p` priority, `-u` unit, `--since`, `-b` boot and
  `--grep` filters (structured argv, capped lines/timeout).
- **Kernel ring buffer** via `dmesg --ctime`.
- **/var/log fallback** listing + tail reads for plain
  files (auth.log, syslog, dpkg.log, … as the distro
  lays them out).

Permissions are respected: journalctl shows only what your
groups allow (adm/systemd-journal), dmesg may need
`dmesg_restrict` off, and unreadable files produce an
honest error naming the permission path — never a silent
empty result dressed as "no logs".

## Views

Entries are parsed to {timestamp, host, unit, pid,
message, severity}. Severity is re-derived from keywords
when the short format carries no priority (failed/error/
segfault → err, warning → warning, panic → crit).
**Error grouping** normalizes digits, hex addresses and
paths so a recurring failure ("sshd: error: maximum
auth attempts") collapses into one counted group with
first/last seen times — that is the event-timeline view.

## Safety

Exports go through the redacted report generator
(Maintenance's `redact_text` when importable, local
equivalent otherwise): passwords/tokens/keys are replaced
before anything leaves the machine. Logs are never
uploaded automatically; copy/export is your explicit act.
