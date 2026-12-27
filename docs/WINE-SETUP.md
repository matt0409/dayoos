# Wine Setup on Dayo OS

Wine support in Dayo OS is owned by the **Phase 7
Compatibility Center** (`dayo-compat`); the Gaming Center
reuses its detection so there is exactly one source of truth
for Wine health, prefixes and storage.

## Installing Wine

- Via the **App Center** (search `wine`) or apt:
  `sudo apt install wine64` (Debian archive) or WineHQ's
  builds — your choice, as the Compatibility Center says.
- Dayo Gaming Center → Runtimes shows the detected
  binaries/version and prefix count from the compat engine.

## Prefixes

- Create: Gaming Center → Runtimes → "Create Wine prefix…"
  (runs `wineboot --init` with `WINEPREFIX` set, after
  confirmation) or the Compatibility Center's Windows tab.
- Prefixes live in the compat home; both centers list the
  same prefixes. Delete a bad prefix by removing its
  directory (confirm first — prefixes hold your Windows
  app data).
- First `wineboot` may fetch Wine Mono/Gecko when the
  packages are present.

## Per-game configuration

Prefix env (`WINEPREFIX`, `WINEDEBUG`…) and DXVK/VKD3D
toggles are set per launch by you or your launcher
(Lutris/Heroic/Bottles each manage their own prefixes for
their games). Dayo Gaming's launch-plan wraps commands
with GameMode/MangoHud only — it never edits prefixes.

## Troubleshooting

Start with `dayo-gaming runtimes` and the Compatibility
Center's Windows tab (health checks). Kernel-level
anti-cheat titles generally cannot run under Wine/Proton
today; that is a compatibility fact, not a Dayo defect.
