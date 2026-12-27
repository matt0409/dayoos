# Cloud Privacy

Cloud features are **off by default**, separately
toggleable, and fully disable-able. Dayo ID is never
required to install or use Dayo OS.

## Per-feature toggles (all OFF initially)

| Toggle               | Guards |
|----------------------|--------|
| Cloud backup uploads | Phase 6 backup → provider uploads |
| Settings sync        | settings bundle export/apply |
| File synchronization | sync engine runs |
| Device discovery     | UDP discovery responder behaviour |
| Clipboard sync       | cross-device clipboard (plus classifier) |
| Remote access        | remote policy + health requests |
| Notification sync    | device notification side channel |

## What can leave the machine (only when you enable it)

- Files in folders you selected, to the provider you
  configured (local folder / your WebDAV server).
- Settings bundles (toggled categories only) to the same.
- Verified Phase 6 backups, if you run an upload.
- Clipboard *text* you send to a paired device, unless
  the classifier refuses it as sensitive.
- A read-only health summary (status counts), if you
  enabled health-report requests.

Nothing else. No telemetry, no analytics, no Dayo
endpoint exists to receive anything.

## Clipboard rules

- Off by default; requires explicit pairing to a device.
- The classifier refuses: password assignments, bearer
  tokens, private keys, API-key shapes, card numbers,
  `secret=…` assignments, credential pairs.
- Passwords/tokens are therefore **never synced as
  clipboard** by Dayo code. (Copy/paste within this
  machine is unaffected.)

## Indicators & control

- Cloud Manager Privacy tab shows every toggle's state;
  the audit log records changes and every share/clipboard
  event with outcomes.
- Disabling a toggle stops the corresponding engine
  paths immediately; queued offline items are reported,
  not silently sent later (sync still requires an
  explicit run).

## Retention

- Local state (sync-state, queue, history, audit, inbox)
  lives under your XDG data home; deleting the data
  directory removes Dayo Cloud's local memory entirely.
- Remote copies are governed by your provider/server —
  Dayo deletes remote files only as part of an explicit
  sync plan you ran, under the rules in
  `FILE_SYNCHRONIZATION.md`.
