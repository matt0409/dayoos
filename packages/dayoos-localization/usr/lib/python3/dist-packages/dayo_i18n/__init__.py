"""Dayo localization & i18n runtime (Phase 24).

Centralized catalogs (usr/share/dayoos-i18n/*.po), a
stdlib PO parser, CLDR-subset regional formatting,
per-user system apply (plasma env script + KDE keys),
timezone/keyboard/fonts management, verified language
packs, and contribution tooling. English is the master
catalog and the universal fallback. A language is only
ever described by its *computed* coverage — never
claimed fully supported on file existence alone.
"""

I18N_VERSION = "1.0.0"
PACKAGE = "dayoos-localization"
MASTER_LANG = "en"
