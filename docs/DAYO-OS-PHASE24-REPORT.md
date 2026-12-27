# Dayo OS Phase 24 Report — Localization & Global Language Support

**Overall Dayo OS remains NOT READY** (C1 no ISO/boot/install
evidence, C2 GUIs never rendered, H1–H3 unchanged).
PR [#15](https://github.com/matt0409/dayoos/pull/15)
(implementation commit `c723884`, 51 files, +5065/−5;
this report follows as its own commit).
Regression: **596/596** (527 prior + 69 new). No tag, no
release. **No language is claimed fully supported** in
this phase (see item 5).

## §20 completion report

1. **Features implemented** — Dayo Language Center GUI +
   `dayo-lang` CLI: display-language priority chain with
   English always as fallback, region-independent formats
   with live previews, XKB keyboard layouts, IBus/Fcitx5
   selection, IANA timezone, font/script readiness,
   SHA-256-verified language packs, computed translation
   coverage + contribution validation, RTL helpers,
   multilingual AI intents. Every control changes real
   per-user system state (Plasma env + KDE keys, read-back
   verified); there are no decorative selectors.
2. **Files created** — `dayo_i18n` (12 modules), 2
   executables, desktop entry + icon, en/fil/es/ar
   catalogs + `packs.json`, in-package doc, debian
   packaging, 69 tests, audit + 12 portal docs + this
   report.
3. **Files modified** — README, CHANGELOG,
   KNOWN-LIMITATIONS, both ISO lists, `build.sh` regex,
   both SBOMs, Phase 16 count test (122→123 / 121→122).
   No previous phase code changed.
4. **Native technologies integrated** — KDE config stack
   (kdeglobals `[Translations]`, kwinrc `[Xkb]`),
   plasma-workspace env scripts, tzdb via `zoneinfo` +
   `timedatectl`, dpkg-query/apt-cache (read-only),
   fc-list when present, Phase 17 AI assistant (lazy,
   read-only explanations), Phase 23 accessibility
   settings respected (never reset).
5. **Languages & coverage results (computed)** — vs the
   42-key English master: en 100% (master/fallback);
   fil **100% file coverage — native-speaker review and
   live testing still pending, NOT claimed supported**;
   es 64%; ar 60%; the other 13 registry languages have
   no pack (English fallback). Fuzzy/empty = missing.
   `claimed_supported` is hard-false everywhere until
   review; the Center/CLI show computed numbers only.
6. **Catalog/i18n results** — stdlib PO parser (msgctxt,
   plurals, multiline, duplicates; fuzzy-before-entry
   association fixed and test-pinned), fallback
   fil_PH→fil→en, per-language CLDR plural categories/
   orders (ar six forms exercised), placeholder-parity
   checks. Retrofitting `tr()` into the ~15 pre-existing
   Dayo apps is inventoried in the audit and **PARTIAL**
   — the Center is catalog-driven end to end; older apps
   are migrated app-by-app later. No "all apps localized"
   claim is made.
7. **Regional formats & timezone results** — live-verified:
   en_US `12/27/2026`, de_DE `27.12.2026`, ja_JP
   `2026/12/27`, th_TH Buddhist `2569`, hi_IN Indian
   grouping `12,34,567.89`, es_ES `1.234,50 €`,
   en_PH `₱1,234.50`, ar_EG Arabic-Indic digits;
   12/24h, week-start and measurement per locale;
   region≠language (`fil_US` formats as US). Timezone:
   599-zone IANA validation tested; system set via
   timedatectl needs a bus (absent here) — preference
   persists and the result says so honestly.
8. **Keyboard/IME results** — kwinrc `[Xkb]` writes +
   env-var IM selection unit-tested; garbage codes
   rejected; Japanese intent maps to `jp`. Actual IME
   text entry (ja/zh/ko/ar), live shortcut switching:
   **NOT TESTED** (no ibus/fcitx5/setxkbmap/display).
   Dayo bundles no IME; frameworks install via App
   Center. Visual layout preview: **NOT IMPLEMENTED**
   in v1 (XKB codes edited textually).
9. **Fonts/scripts results** — filename-scan (fc-list
   when present) per-script reports with tofu-risk +
   suggested Debian packages; ISO already ships
   fonts-noto-core/-cjk + dejavu. Glyph rendering of
   CJK/Arabic/Indic/emoji: **NOT TESTED** (no fc-list/
   display); name-detection ≠ glyph coverage.
10. **RTL results** — ar/he direction registry, Center
    layout-direction switching, directional-icon mirror
    table, LRM/RLM bidi run wrapping, Arabic 6-form
    plurals + digits: logic unit-tested. Live Plasma/
    SDDM/Calamares mirroring, selection and keyboard-nav
    order: **NOT TESTED** (no KDE session here).
11. **Language-pack results** — bundled packs verify
    SHA-256 *before* copy; confirmation gates on
    install/remove; removal deletes manifest files only.
    Tampered-manifest refusal installs nothing (tested).
    System locales/fonts/IMEs are detection-only +
    App Center guidance — never silent installs, never
    pack-borne scripts.
12. **Installer/first-boot results** — existing Calamares
    config kept (zone Asia/Manila, geoip off, us+ph
    keyboards); first-boot flow is Language Center
    choices applying per-user at next login, persisting
    in `~/.config`, never overwriting unrelated prefs
    (tested). Calamares' own UI i18n untouched;
    installer→reboot persistence on a booted ISO:
    **NOT TESTED** (C1).
13. **Multilingual AI + accessibility results** —
    intents tested ("change language to Filipino",
    "set keyboard to Japanese", "24-hour clock",
    ambiguous-timezone refusal, read-only "explain in
    Spanish"); `explain_with_ai` never changes settings
    and degrades honestly when no provider is enabled.
    No private text goes anywhere from localization
    code; audit stores preference values only. Phase 23
    settings untouched by language changes.
14. **Performance impact** — none at idle: no daemon, no
    autostart; catalogs parse on demand in CLI/Center.
    No benchmark claimed (none run honestly).
15. **ISO integration results** — package in both lists,
    `build.sh` strip regex, SBOMs regenerated (trixie
    123 / resolute 122 components), Phase 16 + system
    integration tests pass (explicit install sources,
    bare `Exec=` names enforced). Ships code + catalogs
    only (no user prefs). ISO build/boot **NOT TESTED**.
16. **Git** — branch `arena/3488905e-dayoos`, stacked on
    Phase 23 in PR #15 (still OPEN vs main); impl
    `c723884` pushed and verified via `gh pr view`;
    no force-push, no tag/release; secret sweep clean.

## Classification

| Feature | Label |
|---|---|
| PO parser, fallback chain, plurals, coverage computation | IMPLEMENTED AND TESTED |
| Regional formatting (22-locale CLDR subset) | IMPLEMENTED AND TESTED (subset scope) |
| Language/region/keyboard/env apply + read-back | IMPLEMENTED AND TESTED |
| Timezone preference + IANA validation | IMPLEMENTED AND TESTED |
| Timezone system apply (timedatectl bus) | IMPLEMENTED BUT NOT FULLY TESTED (no bus in sandbox) |
| Verified packs: install/remove/tamper refusal | IMPLEMENTED AND TESTED |
| Contribution validation reports | IMPLEMENTED AND TESTED |
| AI intents (deterministic) | IMPLEMENTED AND TESTED |
| AI explanations via provider | IMPLEMENTED BUT NOT FULLY TESTED (unavailable-provider path tested) |
| Language Center GUI | IMPLEMENTED BUT NOT FULLY TESTED (compiled, never rendered) |
| RTL logic (direction/icons/bidi) | IMPLEMENTED AND TESTED |
| Live RTL desktop mirroring | PARTIALLY IMPLEMENTED (toolkit/live pass pending) |
| Font/script detection | IMPLEMENTED AND TESTED (filename/fc-list) |
| Glyph rendering CJK/Arabic/Indic/emoji | BLOCKED (no fc-list/display here) |
| IME selection (env vars) | IMPLEMENTED BUT NOT FULLY TESTED |
| IME text entry ja/zh/ko/ar | BLOCKED (no IME binaries/display here) |
| Installer/first-boot localization flow | PARTIALLY IMPLEMENTED (Center flow; Calamares UI untouched; reboot persistence untested) |
| Pre-existing Dayo apps retrofit | PARTIALLY IMPLEMENTED (inventoried; Center complete) |
| Visual keyboard-layout preview | NOT IMPLEMENTED (v1 textual XKB codes) |
| Hosted Weblate instance | NOT IMPLEMENTED (PO-native workflow documented) |
| fil/es/ar "fully supported" | NOT IMPLEMENTED — by design until review + live tests (fil 100% file / es 64% / ar 60% computed) |
| Live Plasma/SDDM/ISO verification | BLOCKED (environment absent: no KDE/display/Docker/QEMU) |
