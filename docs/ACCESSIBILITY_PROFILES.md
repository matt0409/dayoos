# Accessibility Profiles

Profiles bundle real settings (+ a few feature extras)
behind one switch. Switching goes through the same
verified apply path as individual settings, with an undo
snapshot taken first.

## Built-in profiles

| Profile | Contents |
|---|---|
| standard | (empty = platform defaults; pair with Restore defaults) |
| low_vision | text ×1.5, interface ×1.25, cursor 48, focus ring 3 |
| high_contrast | high-contrast LAF, text ×1.25, cursor 36 |
| screen_reader | text ×1.25 + Orca autostart preference |
| hearing | visual alerts on |
| motor | sticky keys, repeat delay 1000 ms, double-click 700 ms |
| reduced_motion | reduced motion + reduced transparency |
| simplified | reduced motion + simplified notifications + plain explanations |

Significant changes (high contrast, interface scale,
inversion/colorblind, screen-reader autostart) require
confirmation: `dayo-access apply-profile <name>` exits 3
with the plan until you add `--yes`; the GUI asks in a
dialog naming the changes.

## Custom profiles

```bash
dayo-access set text_scale 1.4
dayo-access profiles snapshot --name travel      # save current
dayo-access profiles rename travel travel-2026
dayo-access profiles export travel ~/travel-a11y.json
dayo-access profiles import ~/travel-a11y.json   # validated, NOT applied
dayo-access apply-profile travel --yes
dayo-access profiles delete travel
```

## Import safety (§11/§16)

Imports are validated **before** storage: unknown setting
keys, wrong types, out-of-range values, unknown extras,
or a missing `dayo-accessibility-profile` marker reject
the whole file. Import never applies anything by itself
and never overwrites built-ins or unrelated settings.
Export files contain settings only — no credentials,
paths, or transcripts.
