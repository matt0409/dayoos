# Language Packs (Phase 24, §6)

## Bundled Dayo packs (verified, offline)

`packages/dayoos-localization/usr/share/dayoos-i18n/packs.json`
pins SHA-256 hashes for the bundled catalogs (`fil.po`,
`es.po`, `ar.po`). Installation:

1. Requires explicit confirmation (`--yes` / GUI dialog).
2. Verifies **every** file's SHA-256 against the manifest
   *before* copying anything; any mismatch/missing file
   refuses the whole install and installs nothing.
3. Copies data files only into the user catalog dir and
   records them in `installed-packs.json`. Translation
   packs never carry or execute scripts.

```sh
dayo-lang packs list
dayo-lang packs install fil --yes   # refuses without --yes (exit 3)
dayo-lang packs remove fil --yes
```

Removal deletes **only** manifest-recorded files; Dayo
refuses to delete files it didn't install. Tampered-pack
refusal is unit-tested. Restart apps to pick up a pack.

## System packs (real Debian packages, guided)

glibc `locales`, Noto font packages, and IME frameworks
(ibus/fcitx5) are *system* packages, detected read-only:

```sh
dayo-lang packs system   # dpkg-query status, no installs
```

Install them through the Dayo App Center / apt with
their normal confirmation and dependency resolution —
Dayo never silently installs system packages as a side
effect of a language change, and never downloads fonts
or packs from unlisted sources. The base ISO already
ships `locales`, `fonts-noto-core`, `fonts-noto-cjk`,
`fonts-dejavu-core`; extra packs are user-installed.

## Coverage in pack listings

`packs list` shows each pack's **computed** coverage vs
the English master (fil 100% file coverage pending
review, es 64%, ar 60%). Coverage never upgrades a pack
to "supported" on its own.
