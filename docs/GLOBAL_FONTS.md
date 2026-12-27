# Global Fonts & Scripts (Phase 24, §8)

## Script → family map

`dayo_i18n.fonts.SCRIPT_FAMILIES` maps ISO scripts to
Noto family names + the Debian packages providing them:
Latn (Noto Sans/DejaVu Sans), Cyrl, Jpan/Kore/Hans/Hant
(Noto Sans CJK), Arab (Noto Sans/Kufi/Naskh Arabic),
Deva, Thai, Hebr, and Emoji (Noto Color Emoji). Chinese
(`zh`) checks both Hans and Hant.

## Detection (read-only)

```sh
dayo-lang fonts ja     # per-script report for a language
```

Detection scans font directories by family *filename*
and uses `fc-list` when present. Each script is reported
`ok` only if a listed family is found; otherwise the
report carries `missing_glyph_risk: true`, a "glyphs may
show as boxes (tofu)" detail, and `suggested_packages`.
Dayo **never downloads fonts silently and never removes
system fonts** — suggested packages install via App
Center/apt with normal confirmation.

## What's in the ISO

`fonts-noto-core` (covers Arabic/Devanagari/Thai/Hebrew
etc.), `fonts-noto-cjk`, and `fonts-dejavu-core` ship in
the base image, so CJK/Arabic/Indic text renders without
extra downloads on a stock install. Color emoji
(`fonts-noto-color-emoji`) is suggested, not bundled, to
avoid needless size; the report says so explicitly.

## Limits

Filename/`fc-list` *family-name* detection proves a
family is installed, not that every glyph/codepoint is
covered; real shaping/rendering of CJK/Arabic/Indic/emoji
in a live session is NOT TESTED in the Phase 24 sandbox
(no fc-list/display). Font scaling itself is a Phase 23
Accessibility setting and is untouched here.
