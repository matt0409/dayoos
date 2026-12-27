# Proton & Compatibility

## Proton

Proton is Valve's Wine-based compatibility layer for Steam
Play (github.com/ValveSoftware/Proton). Dayo Gaming detects
builds under Steam's `compatibilitytools.d` — Valve Proton
and community builds such as GE-Proton (from its GitHub
releases; Dayo does not download or bundle Proton payloads).
DXVK and VKD3D-Proton (bundled with Proton) translate
DirectX 11/12 to Vulkan.

## Labels (Dayo enum)

Verified · Playable · Working with adjustments ·
Experimental · Unsupported · Not tested

The label always travels with its provenance:

- **Dayo OS testing** — measured on Dayo OS hardware/VMs
  (none recorded yet; the database starts empty).
- **User note** — your own recorded result (Gaming Center →
  Compatibility → "Record my result").
- **ProtonDB community** — fetched from protondb.com's
  public summary API (opt-in in config, cached 7 days,
  throttled), mapped platinum→Verified, gold→Playable,
  silver→Working with adjustments, bronze→Experimental,
  busted→Unsupported. Community tiers describe other users'
  systems, not Dayo testing.

## Before you blame Proton

Anti-cheat systems (kernel-level components especially),
DRM, and third-party launchers (EA/Battle.net/Ubisoft…)
inside a prefix can block play even when Proton itself
works. Compatibility entries carry a `problems` field for
exactly this; check the game's ProtonDB page for recent
reports before troubleshooting locally.

## Wine (non-Steam)

Wine prefixes are managed by the Phase 7 Compatibility
Center (single source of truth). Dayo Gaming can create a
prefix (`wineboot`, confirmed) and lists the same prefixes;
health checks live there.
