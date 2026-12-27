# AI Troubleshooting Assistant

`dayo-diagnostics intent "<text>"` / `explain "<error>"`,
backed by `dayo_diag.engine.handle_intent`. The same
intent surface is available to the Dayo AI Assistant
(Phase 17) over authorized diagnostic data.

## Supported questions

- "Why is my computer running slowly?" — measured CPU
  load, memory pressure (PSI), top CPU processes, storage
  warnings → returned as **facts** (measured values with
  sources) separated from **possible causes**
  (interpretations).
- "Why is my CPU usage high?" — top processes over a
  0.5 s sample with owners.
- "Check my system health." — full health synthesis.
- "Find failed system services." — systemd failed units
  (or the honest no-bus reason).
- "Check my disk health." — Phase 26 volumes/low-space +
  SMART pointer.
- "Why is my internet disconnected?" — interface states,
  route presence, resolv.conf excerpt (read-only).
- "Analyze my boot performance." — systemd-analyze data
  or the journal/uptime fallback.
- "Explain this system error: …" — built-in table
  (delegating to Maintenance's explainer when present).
- "Generate a diagnostic report." — preview text only;
  export is a separate explicit step.

## Guardrails

Read-only by construction: intents never signal
processes, never touch services, never run arbitrary
shell, and never bypass polkit. Optional LLM phrasing
(Phase 17 providers you configured) explains the same
fact set; the built-in explanations work offline. Dayo
never claims a problem is "fixed" — fixes are verified
by re-running the relevant check.
