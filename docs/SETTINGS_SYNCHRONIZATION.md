# Settings Synchronization

Settings sync moves a *selected subset* of your KDE
configuration between your own devices through your
configured provider (local folder or WebDAV). It is off
by default and per-category opt-in.

## Categories

| Category     | Contents                                  | Default |
|--------------|-------------------------------------------|---------|
| `kde_globals`| `~/.config/kdeglobals` sections           | off     |
| `fonts`      | font entries from kdeglobals `[General]`  | off     |
| `wallpaper`  | wallpaper image path from Plasma applets  | off     |

(App-specific settings are intentionally out of scope in
v1 beyond what lives in `kdeglobals`.)

## Flow (preview-first, always)

```bash
dayo-cloud settings export     # bundle local toggled categories, rev+1
dayo-cloud settings preview    # diff: remote rev, changed categories, conflict?
dayo-cloud settings apply --yes  # confirmed only; backs up local files first
```

1. **Export** writes `.dayo/settings-bundle.json` on the
   provider with a monotonically increasing local revision.
2. **Preview** compares remote vs local. If both sides
   moved since the last applied revision, it reports a
   **conflict** and nothing changes.
3. **Apply** requires explicit confirmation (`--yes` / GUI
   dialog), copies your current `kdeglobals` (and Plasma
   applets file) into `settings-backups/<timestamp>/`
   under the data home, then merges the remote sections.
   Wallpaper images themselves are synced by the file
   sync engine; the bundle records the path.

## Safety rules

- Never applied silently, never on a timer.
- Rollback = restore the timestamped backup copy.
- Import/export = the bundle file itself (copy it between
  providers to move machines).
- Device overrides: toggle categories per machine in
  Cloud Manager → Settings Sync / Privacy.
