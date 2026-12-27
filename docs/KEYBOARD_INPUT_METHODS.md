# Keyboard Layouts & Input Methods (Phase 24, §9)

## Keyboard layouts (XKB via KWin)

```sh
dayo-lang keyboard status
dayo-lang keyboard set us,ph        # XKB codes, comma separated
dayo-lang intent "set keyboard to Japanese"   # -> jp
```

Layouts persist in Dayo preferences and are written to
`kwinrc [Xkb] Layout` (read-back verified) — the same key
KWin/Plasma uses, so the desktop shortcut switching you
configure keeps working. Invalid codes are rejected.
Language→layout defaults: en→us, fil→ph, es→es, fr→fr,
de→de, ja→jp, ko→kr, zh→cn, ar→ara, pt→br, hi→in, id→id,
nl→nl, ru→ru, th→th, vi→vn, he→il. Choosing a layout
never changes your display language (and vice versa).

## Input methods (IBus / Fcitx5)

Dayo selects the *framework* per user via environment
(`GTK_IM_MODULE`, `QT_IM_MODULE`, `XMODIFIERS=@im=...` in
the Plasma env script):

```sh
dayo-lang input-method status     # configured + binary/env detection
dayo-lang input-method set ibus   # or fcitx5 / none
```

Dayo bundles **no IME**: ibus/fcitx5 install via App
Center as ordinary Debian packages, and status honestly
reports "not present" until then. Japanese/Chinese/
Korean/Arabic *text entry* needs the framework + engine
packages installed on the target machine.

## Honest limits

- Actual IME text entry, layout switching shortcuts in a
  live Plasma session, and per-app IM behaviour are
  **NOT TESTED** in Phase 24 (sandbox has no ibus/fcitx5/
  setxkbmap/display). Env-var selection and kwinrc writes
  are unit-tested; live entry is pending a KDE session.
- Visual keyboard-layout preview: the Center edits XKB
  codes textually in v1 (no rendered layout diagram) —
  PARTIAL. The regional format preview on the Region tab
  covers date/number/currency, not key legends.
- Login-screen keyboard behaviour follows SDDM/KDE
  defaults; Dayo does not claim a secure login OSK
  (Phase 23 position unchanged).
