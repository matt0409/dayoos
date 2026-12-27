# Diagnostic Reports

`dayo-diagnostics report [--format txt|json|html|pdf]
[--out FILE] [--sections os,hardware,boot,services,
resources,storage,network,errors,findings]`

## Sections

`os` (host/kernel/DMI) · `hardware` (Device Manager
inventory + batteries/interfaces) · `boot`
(systemd-analyze/journal) · `services` (unit inventory) ·
`resources` (dashboard areas, memory, PSI, load) ·
`storage` (Phase 26 volumes) · `network` (interfaces) ·
`errors` (journal errors, crashes, kernel log) ·
`findings` (overall status + health checks). Omit
`--sections` for all available; unknown names are
rejected with the valid list.

## Formats

TXT/JSON/HTML render from one dict (HTML is escaped).
PDF requires a converter on the system (pandoc/
wkhtmltopdf/weasyprint-module are probed); without one
the command says so and suggests HTML→print instead of
pretending.

## Redaction & preview (always)

Every string leaf passes through Maintenance's
`redact_text` when importable (local equivalent
otherwise): passwords, tokens, keys and credential
assignments become `[redacted]` — in the preview you
see before export, and in the file. Reports are written
locally only; nothing uploads them. Review the preview
(decisions in it are about *your* machine), then export.
