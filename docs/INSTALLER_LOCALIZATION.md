# Installer & First-Boot Localization (Phase 24, §11/§18)

## What exists before Phase 24 (unchanged)

- Calamares `locale.conf`: zone `Asia/Manila`, geoip
  **disabled**, `keyrclocalization: true`.
- Calamares `keyboard.conf`: layouts `us` + `ph`,
  selected `us`.
- Base ISO ships `locales`, `tzdata`, `console-setup`,
  `keyboard-configuration`, Noto/DejaVu fonts — enough
  for English + Filipino locales without extra downloads.

Calamares' own translated UI (its upstream i18n) is not
modified by Dayo; Phase 24 does not claim a localized
installer *theme*.

## First-boot flow (Phase 24)

1. Installer selects language/region/keyboard/timezone
   as today; Dayo adds no fake steps.
2. At first login, **Dayo Language Center** offers the
   same choices with live format previews; choosing a
   language writes the Plasma env script + `kdeglobals
   [Translations]`, keyboards write `kwinrc [Xkb]`, and
   timezone persists via timedatectl (see
   `TIMEZONE_SUPPORT.md`). Changes apply at next login
   and persist across reboots (files in `~/.config`).
3. Extra language packs install post-boot from the
   verified bundled manifest or via App Center (system
   locales/fonts/IMEs) — never silently during install.

## Persistence & non-overwrite rules

- Re-running the Center never discards other preferences
  (language change preserves region/keyboard/timezone
  and vice versa; unit-tested).
- The installer/App Center flow is never used to reset an
  existing user's locale unexpectedly; generated locale
  artifacts (`/etc/locale.gen` via `locales`) stay under
  normal Debian tooling.
- Audit log records preference changes only (no typed or
  translated text).

## Honest limits

End-to-end installer→first-boot→reboot persistence in a
live VM is **NOT TESTED** in Phase 24 (no ISO boot here;
overall C1 unchanged). File formats and apply logic are
unit-tested against temp HOME/KDE dirs.
