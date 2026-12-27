# Translation Contribution Guide (Phase 24, §13)

## Layout

- Master template: `usr/share/dayoos-i18n/en.po`
  (42 msgids; the English msgid is the key).
- One file per language: `<lang>.po` in the same dir.
- Header carries `Language`, `Version`, `Plural-Forms`.
- Keep `%(name)s` placeholders byte-identical to English;
  keep plural `msgstr[n]` count/order per the language's
  CLDR group (`INTERNATIONALIZATION_ARCHITECTURE.md`).

## Validation before review

```sh
dayo-lang coverage     # missing/fuzzy/duplicates/extra keys,
                       # plural completeness, placeholder mismatches
```

`dayo_i18n.contrib.analyze()` reports, per language:
coverage %, missing keys (absent **or** empty **or**
fuzzy), extra keys not in the master, duplicate msgids,
incomplete plural sets, and placeholder mismatches vs
English. A catalog test in CI additionally pins that every
shipped catalog's key set matches the master exactly.

## Review workflow (no auto-accept)

- Community translations are **never auto-accepted**,
  and never enter security-critical or installer strings
  unreviewed: those stay master-only until a human
  reviewer approves them (documented gate in
  `contrib.py`).
- 100% file coverage ≠ supported: a native-speaker review
  + live UI test pass are required before release notes
  may call a language supported. Filipino (fil) is at
  100% file coverage in Phase 24 and is explicitly
  **pending that review**.
- Weblate can back this workflow where practical
  (PO files are Weblate-native); no hosted instance is
  deployed by this phase — contributions currently land
  as reviewed pull requests, one language per PR, with
  `dayo-lang coverage` output attached.

## Versioning

Bump `Version:` in the catalog header and the pack entry
in `packs.json` together; the SHA-256 manifest is
regenerated at packaging time (hash mismatch = install
refused, see `LANGUAGE_PACKS.md`). User-installed packs
live outside the ISO and update independently.
