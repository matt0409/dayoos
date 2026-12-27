# Phase 24 Audit — Localization & Global Language Support

Date: 2026-12-27. Branch: session branch (PR #15 open).

## §1 findings

- Base: Debian 13 trixie, KDE Plasma 6, SDDM, Calamares
  installer (`dayoos-live` etc/calamares: locale.conf zone
  `Asia/Manila`, geoip disabled; keyboard layouts us+ph),
  Qt6/PyQt6 Dayo apps with **hardcoded English strings**
  (~10k lines of GUI code; grep-verified zero gettext/Qt
  linguist usage, zero .po/.pot/.ts files in repo).
- ISO already ships `locales`, `fonts-noto-core`,
  `fonts-noto-cjk`, `fonts-dejavu-core`; no input-method
  framework (ibus/fcitx5 absent from lists and sandbox).
- Sandbox: python3.11 stdlib `gettext` + `zoneinfo`
  (599 zones) + `locale` present; `localectl`/`timedatectl`
  binaries present (no systemd bus); `msgfmt`/`xgettext`/
  `fc-list`/`setxkbmap`/ibus/fcitx5 ABSENT.
  `/usr/share/fonts/truetype` exists; /usr/share/zoneinfo
  populated.
- Reusable: Phase 23 kdeconfig writer pattern (direct
  verified INI merge), Phase 21 env/settings conventions,
  Phase 17 read-only AI explain, Phase 23 audit pattern.

## Decisions

- New package `dayoos-localization` (`dayo_i18n`), CLI
  `dayo-lang`, GUI Dayo Language Center. Centralized
  catalogs under `usr/share/dayoos-i18n/*.po` parsed by a
  small stdlib PO parser (msgfmt absent in sandbox;
  parser is tested). English is the master + fallback.
- **Translations shipped**: en master (100% of Center
  strings), fil (100% of Center strings, author-translated
  for this phase), es (partial), ar (small RTL set).
  All other §3 languages: registry-listed with computed
  coverage (0% until a pack exists + is reviewed) —
  **none claimed fully supported**. Retro-fitting tr()
  into all 15 existing Dayo apps is inventoried in docs
  and partially demonstrated (Center full; engine status
  strings via catalog) — classified PARTIALLY, not faked.
- Formatting: CLDR-subset data tables for ~19 locales
  (date/time patterns, grouping incl. Indian lakhs,
  currency, week start, metric/imperial) + Arabic-Indic
  digit option. Region independent from language.
- System apply (per-user, real): plasma-workspace env
  script (LANGUAGE/LANG/LC_TIME/LC_NUMERIC/LC_MONETARY/
  IM modules), kdeglobals [Translations] priority list,
  kwinrc [Xkb] layouts; timezone via timedatectl when the
  bus answers + persisted preference + /etc/localtime
  detection. System-wide locale won't write without root.
- Packs: Dayo catalog packs install verified (SHA-256
  manifest) into the user catalog dir, removal
  manifest-scoped. System packs (locales/fonts/IM) are
  detected via dpkg/apt and guided to App Center — never
  silently installed, never arbitrary scripts.
- Fonts: directory-scan detection per script (Noto core/
  CJK already in ISO; Arabic/Devanagari/Thai/Hebrew/emoji
  reported present/missing honestly).
- RTL: ar/he/fa/ur registry direction + bidi helper +
  Center layout-direction switching; live RTL rendering
  NOT TESTED (no KDE/display in sandbox).
- Classification preview: IMPLEMENTED+TESTED: catalog
  parser/fallback/plurals, formatting, timezone enum+
  persistence, keyboard/env apply (temp dirs), packs
  verify/install/remove, contrib reports, bidi helper,
  intents, CLI; PARTIAL: existing-app retrofitting,
  installer (Calamares config present, untouched),
  login screen (SDDM theme); NOT TESTED: live Plasma/
  SDDM/Calamares rendering, IME text entry, real fonts.
