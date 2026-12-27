# Service Manager

Backend `dayo_diag/services.py`; GUI tab "Services"; CLI
`services [--failed]`, `service <unit>`, `service-act
<action> <unit> --yes`, `service-deps <unit>`.

## Integration

systemd only (the Dayo init system), via structured
`systemctl` argv — no shell anywhere:

- `list-units --type=service --all --output=json` for the
  running/stopped/failed inventory with descriptions,
- `show` properties (load/active/sub state, unit-file
  state, fragment path, memory, CPU time, main PID,
  timestamps) for details,
- `show Wants/Requires/After/Before/Conflicts/BindsTo/
  PartOf` for dependencies.

## Actions

`start/stop/restart/reload/enable/disable/mask/unmask`
require explicit confirmation; systemctl itself talks to
the bus and polkit mediates privileges (Dayo never
prompts for or stores passwords, never runs
`systemctl` with sudo silently). Critical units
(`systemd-*`, logind, journald, udevd, dbus,
NetworkManager, sddm, polkit, ssh, cron, timesyncd,
upower, udisks2, bluetooth, resolved) carry warnings;
nothing is ever (dis)abled automatically. Unit names are
validated against a strict pattern before argv building.

## Logs

Per-service logs live in the Log Center (`-u <unit>`).
When no bus is reachable (containers, rescue shells),
reads report `available: false` with systemctl's own
message — the builders still produce exact argv.
