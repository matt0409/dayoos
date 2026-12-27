# Remote Access & Device Management

Phase 21's remote layer is **policy-first and off by
default**. Dayo code opens **no** remote-access listener,
performs **no** remote control, and grants **no** remote
root — hidden or otherwise.

## What exists

- **Policy toggles** (all off): remote-access master
  switch, WireGuard allowance, SSH allowance,
  health-report-request allowance. Enabling anything
  requires explicit confirmation and is audit-logged.
- **Tool status**: presence of `ssh`, `sshd`, `wg` is
  reported honestly (present/absent), never implied.
- **Health-report requests**: a *paired* device may
  request a read-only Phase 19 health summary (status
  counts only — no commands run, no files sent) over the
  sharing channel. Served only when you enabled it;
  every request is logged with the outcome.

```bash
dayo-cloud remote status
dayo-cloud remote enable --yes   # confirmation required (rc 3 without)
dayo-cloud remote disable
dayo-cloud remote audit
```

## What you do yourself

Actual SSH or WireGuard sessions use external tools you
install and configure deliberately (OpenSSH, WireGuard,
Tailscale, RustDesk are all compatible choices — none is
bundled or auto-started). Dayo provides policy, status,
and documentation around them:

- Strong auth stays yours: key-based SSH, WireGuard keys.
- Dayo never opens ports, never escalates privileges, and
  never stores remote credentials.
- Modifications on a target device always require that
  device's user's own authorization — there is no Dayo
  mechanism to bypass it.

## Evaluation notes

WireGuard (kernel, audited, simple) is the recommended
site-to-site/VPN option for reaching your own devices;
SSH with keys is the recommended shell option; Tailscale
is a managed convenience layer over WireGuard with its
own trust implications; RustDesk is a remote-desktop
option you would run deliberately. None of these is
**tested** end-to-end in the Phase 21 sandbox (tools
absent) — their status here is NOT TESTED/NOT SUPPORTED
for bundled operation, and DOCUMENTED for user-run use.
