# Gaming Performance on Dayo OS

## Tools (detected, optional)

| Tool | Role | Dayo Gaming usage |
|---|---|---|
| GameMode | CPU/GPU governors + nice priorities during play | `gamemoderun` prefix when enabled+installed |
| MangoHud | FPS/frame-time overlay | `MANGOHUD=1` env when enabled+installed |
| Gamescope | Valve's micro-compositor (nested sessions) | argv wrap when enabled+installed |
| vkBasalt | Vulkan post-processing (reshade-ish) | `ENABLE_VKBASALT=1` env when enabled+installed |

Launch plans are per-game, reversible wrappers: disabling
the option restores the plain command. Nothing overclocks,
nothing disables security services, nothing persists
system-wide changes.

## System figures

CPU model/load, memory pressure, temperatures and power
profile come live from the **Phase 13 Performance Center**
engine. FPS/frame-time numbers come only from MangoHud's
overlay during actual play — Dayo never fabricates them.

## Gaming Mode

Gaming Mode (Streaming & Gaming Mode tab / `dayo-gaming mode`)
records your current power profile + launch defaults, then
switches the profile via the Performance Center API
(confirmation-gated there too). Restore puts the recorded
values back exactly. No processes are killed, no services
stopped, no notifications policy changed.

## Power guidance

Laptops: the `performance` profile costs battery; Gaming
Mode's restore returns you to `balanced`. The Gaming
Center shows the current profile in Performance tab data
(from Phase 13) so the trade-off is visible, not hidden.

## Measurement honesty

Any FPS/performance claim about a specific title on Dayo
OS requires a host run with MangoHud logging. None exists
yet — see the Phase 18 report.
