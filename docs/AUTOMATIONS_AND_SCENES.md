# Automations & Scenes

Dayo integrates with **Home Assistant's automation
engine** rather than duplicating it:

- **View**: automations, scenes, schedules, and scripts
  listed from live HA entity states (name, state,
  last_triggered, mode).
- **Activate**: scenes via `scene.turn_on`; run scripts
  via `script.turn_on` — through the safety gate.
- **Toggle**: automations via `automation.turn_on` /
  `turn_off`. Turning an automation **off** is classified
  high-risk (confirmation required) because it silently
  changes household behaviour otherwise.
- **History**: Dayo's own audit log records every
  activation/toggle/refusal with timestamps — your
  user-controlled activity history.

```bash
dayo-home ha automations
dayo-home ha scenes
dayo-home control scene turn_on scene.movie_night
dayo-home control automation turn_off automation.morning        # rc3
dayo-home control automation turn_off automation.morning --yes  # confirmed
```

## Creating/editing — NOT IMPLEMENTED (honest)

Modern Home Assistant offers no stable public REST API
for automation CRUD. Creating or editing automation
*definitions* in Dayo is therefore NOT IMPLEMENTED: use
Home Assistant's interface; new/changed automations
appear here immediately for monitoring and control. This
note is shown in the Center UI as well.

## Schedules

`schedules` lists HA `schedule` entities when present;
Dayo creates none. Time-based behaviour stays in HA.
