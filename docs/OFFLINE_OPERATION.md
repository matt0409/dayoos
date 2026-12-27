# Offline Operation

Dayo OS is fully functional offline. Cloud is an
optional layer that must never break the desktop.

## Guarantees

- With everything unconfigured/disabled (the default),
  no cloud code runs at all: no network calls, no
  listeners, no background jobs.
- Dayo ID is never required for install, login, updates
  from local mirrors, backups to local destinations, or
  any desktop feature.
- Cloud failures cannot crash the desktop: provider
  errors surface as status text and audit entries in
  Cloud Manager / `dayo-cloud`, never as exceptions in
  desktop components (the cloud package is separate).

## Offline queue & reconnect

- If a sync run can't reach the provider, planned items
  are persisted to `sync-queue.json` and the run reports
  `offline: true` honestly.
- Reconnecting resumes by re-planning three-way against
  last-sync state — replay is convergent, not blind.
- Settings export/apply and backup upload simply report
  the provider error; nothing is half-applied silently
  (settings apply is local-file based once the bundle is
  fetched; an unfetchable bundle aborts the apply).

## Fully disabling cloud

Cloud Manager → Privacy tab: turn every toggle off, or
remove the `dayoos-cloud` package. Local settings, files,
and Phase 6 backups are unaffected either way. Deleting
`~/.local/share/dayoos/cloud/` removes all local cloud
state (queue, history, audit, inbox).
