# Dayo OS Phase 18 — Repository Audit (§1)

Date: 2026-12-27. Scope: repository after Phase 17 commit
(706ac37, PR #13 open — Phase 18 stacks on this branch).

## As found

- No gaming components existed (grep: only doc mentions of
  Wine/Proton policy in Phase 7 compat docs).
- All gaming binaries absent in sandbox: steam, wine,
  vulkaninfo, gamemode, mangohud, gamescope, lutris, heroic,
  bottles, sunshine, moonlight, vlc, mpv, kodi, jstest,
  evtest, pactl. `ping` present. → Detection-and-guidance
  architecture with fixture/stub-tested parsers; live gaming
  is a host item.
- Reusable engines (verified): Phase 7 compat
  `windows_status()`/`list_wine_prefixes` (Wine authority —
  reused, not duplicated), Phase 13 perf
  `overview()`/`profile_current()`/`profile_set(confirm=)`
  (power profiles with built-in confirmation+recording),
  Phase 9 devices `gpus()`/`network_interfaces()`
  (correct keys: operstate/kind), Phase 14 security
  `firewall_status()` (read-only in diagnostics).
- Policy constraints carried in: never bundle proprietary
  payloads (Steam/Proton payloads detected+guided only —
  Phase 7 policy), never disable security for performance
  (Phase 14), no fabricated data (Phases 13–17),
  confirm+polkit delegation (owning tool keeps privilege).
- ISO integration points (test-enforced): lists ↔ dirs,
  build.sh strip regex, SBOM counts, desktop Exec/Icon,
  unique binaries. New package `dayoos-gaming` added to all.
- Dependencies check: gamemode/vulkan-tools/mesa drivers/
  vlc/mpv are Debian-archive Suggests; mangohud/gamescope
  availability varies (documented, detected at runtime);
  Steam not redistributable via Dayo (Valve terms).

## Design decisions

1. New package `dayoos-gaming` (house pattern): config,
   runtimes, library, graphics, controllers, compatdb,
   performance, gamingmode, network, entertainment,
   streaming, engine; CLI `dayo-gaming`; GUI
   `dayo-gaming-center` (8 tabs).
2. Library honesty: Steam VDF/ACF parsing + desktop scan +
   custom entries only; sizes from Steam records.
3. Compatibility provenance strictness: fixed label enum;
   local DB (dayo-test/user) vs ProtonDB community are
   separate sources, ProtonDB opt-in+cache+attribution,
   mapping documented in code/docs.
4. Gaming Mode = recorded snapshot + Phase 13 profile API;
   no service kills, no security touches, exact restore.
5. Network diagnostics read-only (ping parse, resolv.conf,
   firewall status) — advisory notes only.
