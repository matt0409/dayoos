# Dayo Localization Overview (Phase 24)

Dayo Language Center (`dayoos-localization`) manages the
real per-user system language: display-language priority,
independent region formats, keyboard layouts, input
method, timezone, fonts/scripts, verified language packs,
and computed translation coverage. Every control changes
actual system state (Plasma env script + KDE keys) —
there are no decorative selectors. English is the default
and the universal fallback.

## Quick start

```sh
dayo-lang status                 # full overview (JSON)
dayo-lang languages              # registry + computed coverage
dayo-lang set-language fil,en    # persist + apply (next login)
dayo-lang set-region PH          # region is independent
dayo-lang formats de_DE          # live format preview
dayo-lang coverage               # per-language translation report
dayo-lang packs list             # bundled packs + coverage
dayo-lang intent "change language to Filipino"
```

GUI: **Dayo Language Center** (`dayo-language-center`),
7 tabs, fully driven through the same catalogs.

## Languages and honest coverage

Coverage is **computed** from catalog files against the
42-key English master (`en.po`) — never claimed from file
existence. Fuzzy or empty entries count as missing.

| Language | Catalog | Computed coverage | Status |
|---|---|---|---|
| English (`en`) | master | 100% (42/42) | fallback, always present |
| Filipino (`fil`) | `fil.po` | 100% file coverage | **not yet claimed supported** — native review + live testing pending |
| Spanish (`es`) | `es.po` | 64% | partial; gaps fall back to English |
| Arabic (`ar`) | `ar.po` | 60% | partial; RTL set |
| other 13 registry languages | — | no pack | English fallback until reviewed packs exist |

A 100% number still requires human review before any
"fully supported" claim (see
`TRANSLATION_CONTRIBUTION_GUIDE.md` and
`LOCALIZATION_TESTING.md` for what is/isn't tested).

## Applying changes

Language/region/input-method changes write
`~/.config/plasma-workspace/env/10-dayo-locale.sh` and
`kdeglobals [Translations]` (read-back verified, takes
effect at next login); keyboards write `kwinrc [Xkb]`;
timezone uses `timedatectl` when the system bus answers
(the preference is always persisted and reported
honestly). User data and other preferences are preserved
across language changes.

## Companion docs

`INTERNATIONALIZATION_ARCHITECTURE.md`,
`LANGUAGE_PACKS.md`, `RTL_SUPPORT.md`, `GLOBAL_FONTS.md`,
`KEYBOARD_INPUT_METHODS.md`, `REGIONAL_FORMATS.md`,
`TIMEZONE_SUPPORT.md`, `INSTALLER_LOCALIZATION.md`,
`MULTILINGUAL_AI.md`, `LOCALIZATION_TESTING.md`.
