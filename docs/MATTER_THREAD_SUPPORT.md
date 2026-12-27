# Matter & Thread Support — EXPERIMENTAL

**Status: EXPERIMENTAL. Detection only. NOT TESTED with
any real hardware. No Matter/Thread compatibility is
claimed.**

Dayo Smart Home Center's Matter & Thread tab reports
only what can be detected locally:

- Presence of `matter-server` / `chip-tool` binaries or
  the `matter_server` Python module (usually absent —
  reported as such).
- Thread-like network interfaces (`wpan*`, `thread*`) in
  `/sys/class/net` (802.15.4/Thread border-router hints).
- `_matter._tcp` mDNS records, if a discovery run you
  authorized happened to see any.

## Not implemented

- Matter commissioning (pairing new devices) — Dayo has
  no Matter controller/fabrics implementation.
- Matter device status/control — use a real controller
  (Home Assistant's Matter integration with a Thread
  border router is the documented path; Dayo then sees
  those devices through Home Assistant, §3).
- Thread network management/credentials — NOT SUPPORTED.

## Why so conservative

Matter commissioning involves CASE/PASE certificates,
fabrics, and operational datasets; doing it halfway or
untested would be worse than not doing it. Features here
graduate only after testing with a real controller +
device on the target OS base. Until then this tab is an
honest "what's present" panel, labelled EXPERIMENTAL in
the UI, CLI, and docs.
