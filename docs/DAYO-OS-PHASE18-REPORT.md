# Dayo OS Phase 18 — Gaming & Entertainment Report (§20)

Date: 2026-12-27. Branch `arena/3488905e-dayoos` (Arena-pinned;
PR #13 was still open, so Phase 18 stacks on Phase 17 there —
merge/split at maintainer discretion). No release published.

## 1. Gaming Center implementation status: IMPLEMENTED (PARTIAL verification)

`dayo-gaming-center` (8 tabs) + `dayo-gaming` CLI over the
`dayo_gaming` engine. Dashboard, library, compatibility,
runtimes, graphics/controllers, performance, entertainment,
streaming/Gaming Mode — all wired to real detected data.
GUI compiled, never rendered here (C2 class).

## 2. Steam integration status: PARTIAL (detection+guidance)

Detection (binary + roots), library parsing
(`libraryfolders.vdf`/`appmanifest_*.acf`, real sizes),
launch via `steam://rungameid/…`, Proton-build discovery,
storage reporting. **Not installed/bundled/redistributed**
(proprietary, Valve terms) — install guidance delegates to
App Center/upstream. No real Steam client run (absent here).

## 3. Wine and Proton status: PARTIAL (delegated detection)

Wine via Phase 7 compat `windows_status()` (single source
of truth: binaries, prefixes, storage); prefix creation =
confirmed `wineboot` argv into the compat home. Proton:
builds discovered under `compatibilitytools.d` (Valve +
GE-Proton naming); DXVK/VKD3D-Proton ride along with
Proton itself. No Wine/Proton execution tested (absent).

## 4. Vulkan and GPU support: PARTIAL (analysis implemented)

GPU inventory (Phase 9), ICD classification (incl.
software-only llvmpipe flagging), `vulkaninfo --summary`
and `glxinfo` parsers, per-vendor missing-package analysis
against real dpkg data, NVIDIA guidance-only handling.
Parser/discovery logic fixture-proven; no Vulkan device
exercised (no binaries/GPU here). The brief's Ryzen 5
3400G + GTX 1050 Ti target is noted as a future host-test
configuration — **not tested, no results claimed**.

## 5. Gaming performance tools: PARTIAL (detection + plans)

GameMode/MangoHud/Gamescope/vkBasalt detection; reversible
per-launch plans (argv wrappers + env) with explicit
skipped-reasons; live CPU/RAM/temp/profile via Phase 13.
FPS only via MangoHud overlay — nothing invented. No tool
installed/run here.

## 6. Controller support: PARTIAL (inventory implemented)

sysfs scan (names, VID/PID, by-id, connection kind from
sysfs path, battery where exposed), labelled name hints,
jstest/evtest guidance, Bluetooth pairing guidance.
Fixture-proven; no physical controller tested.

## 7. Compatibility database status: IMPLEMENTED

Local DB (Dayo-test/user sources only, fixed label enum,
problems/suggested-config fields, last-verified dates) +
opt-in ProtonDB client (public summary API, documented
tier→label mapping, 7-day cache, stale-on-error,
attribution on every record). Starts empty by design —
no fabricated ratings anywhere (source-hygiene test
asserts no invented game ids in shipped code).

## 8. Entertainment Center status: PARTIAL

VLC/mpv/Kodi/Jellyfin/Plex detection, on-request media
folder scans (kind/size/count), ffprobe metadata parsing,
JSON playlists, xdg-mime associations, argv launches.
Fixture/stub-proven; no real playback (players absent).

## 9. Streaming support: PARTIAL (detect + warn, never run)

Sunshine/Moonlight/Remote Play status; sunshine.conf
parsing surfaces port/auth presence (never values) with
warnings; LAN-only/auth policy documented. Nothing
auto-started, no ports/firewall touched. No live session.

## 10. Gaming Mode status: IMPLEMENTED (logic-tested)

Snapshot/apply/restore via Phase 13 `profile_set` with
recorded previous profile + launch defaults; confirmation
required both ways; no service kills/security touches/
overclocking. Fake-perf roundtrip tests pass; real
power-profilesctl path untested here.

## 11. ISO integration status: PARTIAL (wiring complete)

`dayoos-gaming` in both build lists + build.sh strip
regex; built by the generic packages loop; SBOMs
regenerated (trixie 117 / resolute 116 components);
integration tests pass. Package is small (stdlib+Qt);
heavy runtimes/players stay install-on-demand (Suggests),
keeping ISO size impact minimal. No ISO built (C1).

## 12. Hardware testing results: NOT TESTED

No physical hardware, Vulkan, controllers, or gaming
binaries available in this environment. The suggested
Ryzen 5 3400G + GTX 1050 Ti system remains a future
host-verification target; zero FPS/benchmark figures are
claimed anywhere.

## 13. Dependencies installed or added

Code: none new (stdlib + PyQt6 + existing Dayo engines).
Package Suggests: gamemode, vulkan-tools,
mesa-vulkan-drivers, vlc, mpv, pipewire-utils,
pulseaudio-utils (Debian archive). External/optional,
detected not bundled: Steam, Proton/GE-Proton, MangoHud,
Gamescope, Lutris, Heroic, Bottles, Sunshine, Moonlight,
Kodi, Jellyfin.

## 14. Files created or modified

Created: `packages/dayoos-gaming/` (12 engine modules, CLI,
GUI, desktop entry, icon, debian packaging, doc, 42 tests),
`docs/GAMING-CENTER.md`, `STEAM-SETUP.md`,
`PROTON-COMPATIBILITY.md`, `WINE-SETUP.md`,
`GPU-AND-VULKAN.md`, `CONTROLLER-SUPPORT.md`,
`GAMING-PERFORMANCE.md`, `ENTERTAINMENT-CENTER.md`,
`GAME-STREAMING.md`, `GAMING-TROUBLESHOOTING.md`,
`DAYO-OS-PHASE18-AUDIT.md`, this report.
Modified: both `build/packages.*.list`, `build/build.sh`,
`release/*.spdx.json`, `tools/tests/test_phase16_release.py`
(counts), `README.md`, `CHANGELOG.md`,
`docs/KNOWN-LIMITATIONS.md`. No existing component behavior
changed (compat/perf/devices/security reused read-only or
via their confirmed APIs).

## 15. Build and test results

**328/328 PASS** same-tree (286 prior + 42 new): VDF/ACF
parsing, desktop discovery filtering, custom entries +
history, runtime honests, Proton discovery, prefix-name
validation, compat DB + ProtonDB cache/mapping/provenance,
vulkaninfo/glxinfo/ICD parsing, vendor missing-deps,
controller sysfs fixtures, launch-plan wrapping/skips,
Gaming Mode roundtrip with fake perf, ping/DNS/diagnose
parsers, ffprobe/media-scan/playlists, sunshine-conf
auth hygiene, engine overview-with-everything-absent,
source hygiene. CLI smoke-tested live (honest absent
states, real network measurement, compat roundtrip,
--yes refusals). ISO/boot/GUI-render: NOT TESTED (C1/C2).

## 16. Known issues

- GUI compiled, never rendered (C2 class).
- No real Steam/Wine/Proton/Vulkan/controller/media/
  streaming execution possible here (binaries absent).
- ProtonDB tier→label mapping is a documented convenience,
  not equivalence (community vs Dayo testing stays labelled).
- Lutris SQLite library import not implemented (desktop
  entries + custom entries cover discovery in v1).
- Gamescope/MangoHud package availability varies by
  source — detection reports reality either way.
- **Overall status remains NOT READY** (C1/C2/H1–H3).

## 17. Git branch and commit identifiers

Branch `arena/3488905e-dayoos`, stacked on Phase 17
(`706ac37`, PR #13 open). Phase 18 commit = HEAD at push
(see `git log`). No tag/release/publication.
