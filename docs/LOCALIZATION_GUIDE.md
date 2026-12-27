# Localization Guide for Dayo Developers

## Strings

- Keep user-visible strings in one place in your code and
  reference them consistently; Qt's `tr()` convention is
  available in PyQt6 (`self.tr("...")`) for catalog-based
  translation.
- AppStream translatable fields: `name`, `summary`,
  `description` support `xml:lang` — the SDK generates
  `en` by default; add translations by extending the
  generated metainfo at packaging time with your
  configured languages (document your choice in README).

## Layouts (including RTL)

- Qt layouts mirror automatically for RTL locales when
  the strings are translated — avoid hard-coded
  left/right positioning and directional icons that imply
  flow (use "start/end" semantics).
- Dates/numbers: format via locale-aware Qt classes
  (`QLocale`) rather than hand-rolled strings.

## Catalogs

- Ship `.ts`/`.qm` Qt translation files in your payload
  and load them in `main()` (standard Qt translator
  install). The SDK templates keep a `resources/` folder
  for such assets; declare the files in your README so
  reviewers know they are compiled catalogs, not blobs.

## RTL smoke check

Switch Plasma language to an RTL locale (e.g. Arabic) in
a VM/session and verify: window chrome, menus, and tables
mirror; icons that indicate direction (play/next) remain
sensible; no text clips. Qt handles mirroring — your job
is to not defeat it with absolute geometry.
