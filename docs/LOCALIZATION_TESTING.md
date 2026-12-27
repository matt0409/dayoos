# Localization Testing (Phase 24, §16)

## Run

```sh
python3 -m unittest discover -s packages/dayoos-localization/tests -t .
# 69 tests: catalogs/PO parser, plurals, formatting, RTL,
# fonts detection shape, system apply (temp HOME/KDE dirs),
# verified packs (incl. tampered-hash refusal), CLI, packaging.
```

Full-repo regression command and totals are recorded in
`docs/DAYO-OS-PHASE24-REPORT.md`.

## What is proven here (sandbox)

- PO parse of all shipped catalogs; key-set equality with
  the en master; fuzzy=missing; fallback fil_PH→fil→en.
- Plurals: en/fil 2-form, ar 6-form selection.
- Formatting: de/es/hi/th/ar examples incl. Buddhist year,
  Indian grouping, Arabic-Indic digits, region≠language.
- Apply: env script + kdeglobals/kwinrc writes read back
  from temp dirs; garbage codes rejected; preferences
  preserved across unrelated changes; audit stores no text.
- Packs: confirmation gates, SHA-256 verify, tamper
  refusal installs nothing, manifest-scoped removal.
- CLI end-to-end via subprocess (status/set-language/
  formats/coverage/packs/intent, exit codes 0/1/2/3).

## NOT TESTED here (no display/KDE/IME/fonts tooling)

- Live Plasma/SDDM widget rendering in any language,
  RTL mirroring/selection/keyboard navigation in windows.
- Actual IME text entry (ja/zh/ko/ar) — no ibus/fcitx5.
- CJK/Arabic/Indic/emoji glyph rendering — no fc-list/
  display; detection is by filename only.
- Calamares installer localization + first-boot→reboot
  persistence on a booted ISO (C1 unchanged).
- Screen-reader announcements in non-English languages.

File existence in `/usr/share/dayoos-i18n` is **not**
support: support requires computed coverage + human
review + a live-session pass (see
`TRANSLATION_CONTRIBUTION_GUIDE.md`). Future verification
checklist: boot ISO → pick fil in Center → relogin →
observe Filipino UI, ₱ formats, ph keyboard, Asia/Manila
zone; switch to ar → RTL layout + Arabic-Indic digits;
install ibus-ja from App Center → type Japanese; reboot →
confirm persistence.
