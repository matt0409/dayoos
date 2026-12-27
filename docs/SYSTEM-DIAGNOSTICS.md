# Dayo Diagnostics Center

The Diagnostics tab of the Maintenance Center and
`dayo-maintenance diagnostics` expose the system's real
logs with bounded queries and built-in explanations.
Nothing is uploaded anywhere; sharing happens only when
you export a file and send it yourself.

## Queries (227-entry cap by design)

| View | Source |
|---|---|
| Journal (this boot / previous boots / user) | `journalctl -o short-iso` with `--since/--until`, `-p` priority, and client-side text filter |
| Failed services | `systemctl --failed` |
| Kernel ring buffer | `dmesg --ctime` (when permitted) |
| Package state | `dpkg --audit` + Update Center overview |
| Boot analytics | Performance Center `boot_analysis` |

```bash
dayo-maintenance diagnostics
dayo-maintenance diagnostics --since -7d
dayo-maintenance diagnostics --export ~/dayo-diagnostics.json
```

Output is capped (`-n`, max 5000 lines fetched) so a huge
journal can never hang the GUI; narrow with `--since`,
priority, or the filter box.

## Built-in explanations

Common error patterns (OOM kills, I/O errors, segfaults,
firmware load failures, dependency errors, emergency mode,
network/DNS failures, Btrfs errors, failed units) are
matched locally and explained in plain language with the
next manual step. Explanations are deterministic text —
no cloud call. The Dayo AI (Phase 17) may additionally
explain a report section on request; its answer is text
for you and can never run a repair (see PHASE19 report).

## Redacted exports

Exports are **redacted by default**: emails, `password=`/
`token=`/Bearer values, home-directory paths, private IPs
and hostnames are masked before writing. The on-screen raw
view stays raw (it is your machine), but anything leaving
the machine through an export is masked:

```bash
dayo-maintenance diagnostics --export ~/diag.json          # redacted (default)
dayo-maintenance diagnostics --export ~/diag-raw.json --no-redact
# WARNING printed — raw logs may contain emails/IPs/paths
```

## Limitations

- In containers/no-bus environments, systemctl views
  report unavailable honestly; journal file-based access
  may still work.
- `dmesg` may require privileges depending on
  `kernel.dmesg_restrict`; the view reports that instead
  of failing silently.
