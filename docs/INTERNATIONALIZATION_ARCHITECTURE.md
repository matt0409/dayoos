# Internationalization Architecture (Phase 24, §4)

## Centralized catalogs, keys not hardcoded strings

All first-party localization lives in one place:
`/usr/share/dayoos-i18n/*.po` (user packs override in
`~/.local/share/dayoos/localization/catalogs/`). The
English `msgid` **is** the key; the English master
(`en.po`, 42 keys) is the source of truth. Code calls
`Translator.tr("Apply")` / `ngettext(...)` (dayo_i18n)
instead of embedding display strings; `%(name)s`
placeholders must stay identical in every translation
(enforced by contrib checks at test time).

## PO parsing without external tools

`dayo_i18n.catalog` is a small stdlib PO parser
(msgctxt, plurals, multiline, fuzzy flags, duplicates).
Dayo images don't rely on `msgfmt` being installed;
system `gettext`-compiled catalogs from other apps are
untouched. Fuzzy entries are treated as untranslated
(standard gettext behaviour) and counted against
coverage.

## Fallback chain

`fil_PH → fil → en`: exact tag, then language, then the
English master. Unknown languages (e.g. `de` with no
pack) resolve to English strings — never to an empty UI.
Region is resolved independently for *formatting*
(`fil_US` formats as US), see `REGIONAL_FORMATS.md`.

## Plurals (CLDR categories)

Per-language plural rules and PO form order are built in
(`locales.PLURAL_ORDERS`): en/fil/es/de/pt/nl/hi =
`one,other`; ja/ko/zh/id/th/vi = `other`; fr =
`one,many,other`; ru = `one,few,many,other`; ar =
`zero,one,two,few,many,other`; he = `one,two,many,other`.
Arabic's six forms are exercised in tests.

## Formatting

`dayo_i18n.locales` provides CLDR-subset data for 22
locales (17 registry languages): date/time patterns
(incl. Thai Buddhist year), month/weekday names, number
grouping (western + Indian lakh/crore), currency,
week start, measurement, and Arabic-Indic digits.
Existing Dayo apps that format via Qt `QLocale` keep
working; Dayo's own Center/CLI use this module so output
is testable headlessly (see pre-existing
`docs/LOCALIZATION_GUIDE.md` for third-party app guidance).

## Retrofit status (honest PARTIAL)

The Language Center itself is catalog-driven end to end.
Retrofitting `tr()` into the ~15 pre-existing Dayo apps
(48k+ lines of GUI code written before Phase 24) is
**inventoried in `docs/DAYO-OS-PHASE24-AUDIT.md` and not
done in this phase** — those apps keep their existing
strings until migrated app-by-app. No phase claims
"all Dayo apps localized".
