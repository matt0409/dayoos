# Dayo Localization (Phase 24)

Native localization layer: Dayo Language Center GUI +
`dayo-lang` CLI over the `dayo_i18n` engine.

- Display-language priority with English fallback,
  independent region formats, keyboard layouts, input
  method selection, timezone, font/script readiness.
- Centralized PO catalogs (`/usr/share/dayoos-i18n`):
  en master (42 keys), fil (100% file coverage, review
  pending), es (64%), ar (60%) — coverage is computed,
  never claimed from file existence.
- Verified language packs: SHA-256 manifest, explicit
  confirmation, manifest-scoped removal; system
  locales/fonts/IMEs via Dayo App Center only.
- Changes apply per-user (Plasma env + KDE Translations
  + KWin Xkb) at next login, read-back verified.

Docs: docs/LOCALIZATION_OVERVIEW.md and companions in
the Dayo OS repository (INTERNATIONALIZATION_ARCHITECTURE,
LANGUAGE_PACKS, TRANSLATION_CONTRIBUTION_GUIDE,
RTL_SUPPORT, GLOBAL_FONTS, KEYBOARD_INPUT_METHODS,
REGIONAL_FORMATS, TIMEZONE_SUPPORT,
INSTALLER_LOCALIZATION, MULTILINGUAL_AI,
LOCALIZATION_TESTING).
