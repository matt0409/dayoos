# Visual designer

## Design format

`design.json` at the project root (versioned,
documented, hand-editable JSON = source of truth):

```json
{
  "format": "dayo-design",
  "version": 1,
  "window": {"title": "My App", "width": 640, "height": 400},
  "components": [
    {"id": "go_button", "type": "button",
     "x": 24, "y": 64, "width": 140, "height": 34,
     "parent": null, "properties": {"text": "Say hello"}}
  ]
}
```

Component types: label, button, lineedit, textedit,
checkbox, combobox, list, image, panel, progressbar,
spinbox. `parent` nests components (panels); the
hierarchy validates ids, duplicates, cycles.

## Code generation & manual-edit protection

Generation writes `src/ui_<slug>.py` and records its
SHA-256 in `src/.dayo-generated.json`. The marked USER
block is preserved verbatim across regenerations. If
you edited outside the USER block, the checksum
mismatches and generation **refuses** unless forced —
forcing keeps a `.py.bak` first. `src/main.py` is never
regenerated.

The canvas is a **preview** and says so; the generated
source (compiled by `dayo-studio build`) is the real
artifact. Layout uses absolute geometry by design —
Dayo visual apps are small windows; switch to layout
classes in main.py for responsive apps.
