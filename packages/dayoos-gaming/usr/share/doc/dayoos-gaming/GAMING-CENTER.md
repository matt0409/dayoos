# Dayo Gaming Center

Dayo Gaming Center (`dayo-gaming-center`, CLI: `dayo-gaming`)
is Dayo OS's native gaming & entertainment hub (Phase 18).

- **Library** — real games discovered from Steam manifests
  (`libraryfolders.vdf` + `appmanifest_*.acf`), desktop
  launchers (Steam/Lutris/Heroic/Bottles) and your custom
  entries. Nothing invented; sizes from Steam's records.
- **Compatibility** — local database of Dayo-tested/user
  results with fixed labels (Verified → Not tested), plus
  optional ProtonDB community lookups, always labelled with
  source and fetch date. Anti-cheat/DRM caveats included.
- **Runtimes** — Steam, Wine (via the Phase 7 Compatibility
  Center), Proton builds, Lutris/Heroic/Bottles: detected,
  never bundled. Install guidance delegates to the App
  Center/upstream; Wine prefixes are the compat engine's.
- **Graphics** — GPUs (Device Manager), Vulkan ICDs +
  `vulkaninfo`, OpenGL renderer, missing-package analysis.
  Driver guidance only; nothing auto-installs.
- **Controllers** — sysfs inventory with connection kind and
  battery where exposed; name hints labelled as hints.
- **Performance** — GameMode/MangoHud/Gamescope/vkBasalt
  detection and reversible per-launch plans; live CPU/RAM/
  temp/power via Performance Center. No overclocking.
- **Gaming Mode** — recorded, reversible power-profile +
  launch-default snapshot via the Phase 13 API.
- **Entertainment** — VLC/mpv/Kodi detection, your media
  folders (scan on request), ffprobe metadata, playlists,
  `xdg-mime` associations. No bundled media.
- **Streaming** — Sunshine/Moonlight/Steam Remote Play
  status with LAN/auth safety warnings; never auto-started.

Full documentation: docs/GAMING-CENTER.md, STEAM-SETUP.md,
PROTON-COMPATIBILITY.md, WINE-SETUP.md, GPU-AND-VULKAN.md,
CONTROLLER-SUPPORT.md, GAMING-PERFORMANCE.md,
ENTERTAINMENT-CENTER.md, GAME-STREAMING.md,
GAMING-TROUBLESHOOTING.md.
