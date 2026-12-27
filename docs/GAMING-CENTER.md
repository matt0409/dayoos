# Dayo Gaming Center

`dayo-gaming-center` (CLI: `dayo-gaming`, package
`dayoos-gaming`) is Dayo OS's native gaming & entertainment
hub (Phase 18), built on the Phase 9/11/13/14 engines.

## Tabs

- **Overview** — detected runtimes, library size, graphics,
  controllers, Gaming Mode state. All measured, none assumed.
- **Library** — games discovered *only* from Steam manifests
  (`libraryfolders.vdf` + `appmanifest_*.acf`), desktop
  launchers (steam/lutris/heroic/bottles) and your custom
  entries. Launch shows the game's compatibility label first.
  Launch history is recorded locally.
- **Compatibility** — lookup by name/AppID. Local entries
  (Dayo-tested or your own notes, fixed label enum) come
  first; ProtonDB community data appears only when enabled,
  always labelled with source + fetch date. "Not tested" is
  the honest default — Dayo never invents ratings.
- **Runtimes** — Steam, Wine (Phase 7 Compatibility Center
  remains the authority), Proton builds under Steam's
  compatibilitytools.d, Lutris/Heroic/Bottles: detected with
  install guidance. **Nothing proprietary is bundled or
  silently installed.** Wine prefix creation runs `wineboot`
  only on your explicit confirmation.
- **Graphics & Controllers** — GPUs (Device Manager), Vulkan
  ICDs, `vulkaninfo`, OpenGL renderer, missing-package
  analysis; controllers from sysfs with battery where the
  kernel exposes it (name hints labelled as hints).
- **Performance** — GameMode/MangoHud/Gamescope/vkBasalt
  detection, launch-plan builder (reversible per-game
  wrappers), live CPU/RAM/temp/power from Performance
  Center. FPS only via MangoHud overlay — never invented.
- **Entertainment** — VLC/mpv/Kodi detection, scan your
  media folders on request (ffprobe metadata when present),
  playlists, `xdg-mime` defaults.
- **Streaming & Gaming Mode** — Sunshine/Moonlight/Remote
  Play status with LAN/auth warnings (never auto-started,
  never exposed); Gaming Mode apply/restore recording the
  previous power profile + launch defaults via the Phase 13
  API.

## Hard limits (by design)

No bundled games/runtimes/media; no auto-installs; no
overclocking; firewall/security never disabled; compatibility
Carry-over: anti-cheat, DRM, external launchers and
kernel-level protections can block titles regardless of
Proton tiers — entries say so.

See STEAM-SETUP.md, PROTON-COMPATIBILITY.md, WINE-SETUP.md,
GPU-AND-VULKAN.md, CONTROLLER-SUPPORT.md,
GAMING-PERFORMANCE.md, ENTERTAINMENT-CENTER.md,
GAME-STREAMING.md, GAMING-TROUBLESHOOTING.md.
