# Process Manager

Backend `dayo_diag/processes.py`; GUI tab "Processes"; CLI
`processes`, `process <pid>`, `tree`, `signal`, `renice`.

## Reading

Every `/proc/<pid>` is parsed (comm with spaces/parens
handled via the last-`)` rule): pid, ppid, state, session,
threads, utime/stime jiffies, nice, RSS bytes, uid→owner
name, exe path, cmdline. Kernel threads (ppid 0 / empty
cmdline) are included and flagged. CPU% is measured over
an explicit sample window (0.5 s in the GUI/one-shot CLI;
`monitor` uses its own window) — sorting is by CPU% then
RSS in code, filterable by text in the GUI.

Hierarchy: `tree` prints ppid chains; process details show
children and the parent's comm (application identification
via exe/comm/cmdline).

## Actions and protections

- **Signals**: TERM/INT/HUP/QUIT/STOP/CONT/USR1/USR2 with
  confirmation; `KILL` additionally needs `--force`.
- **Hard refusals**: PID ≤ 1, kernel threads, and the
  Diagnostics process itself can never be signalled.
- **Critical warnings**: systemd units, logind, dbus,
  NetworkManager, sddm, sshd, polkit, kwin, plasmashell,
  pipewire etc. warn loudly before any signal.
- **Ownership**: `os.kill` permission errors are reported
  honestly with guidance to polkit/administrator tools —
  Dayo never silently escalates.
- **Renice**: `os.setpriority` where allowed; raising
  priority above your own requires root and returns the
  exact `pkexec renice` plan instead of failing quietly.

Every action is audited (pid, signal, warning flag).
