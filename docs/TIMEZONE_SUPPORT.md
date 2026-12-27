# Timezone Support (Phase 24, §10)

## Source of truth: IANA tzdb

Available zones (599 in the Phase 24 sandbox) come from
Python `zoneinfo`/the system tzdb — the same database
glibc and systemd use, including DST rules. Dayo ships
no timezone data of its own.

```sh
dayo-lang timezone status    # saved preference + detected zone
dayo-lang timezone list      # all IANA zones
dayo-lang timezone set Asia/Manila
dayo-lang intent "change timezone to Manila"   # unambiguous substring
dayo-lang intent "change timezone to America"  # ambiguous -> candidates, no change
```

Invalid zones are rejected against the IANA list.
Ambiguous AI-intent matches return the candidate list
and change nothing.

## Applying

`set` writes via `timedatectl set-timezone` when the
system bus answers. The per-user preference is **always**
persisted first and the result reports honestly:
`applied: true` only when timedatectl succeeded;
otherwise "preference still saved" with the detected
zone (`/etc/localtime` symlink / `timedatectl show`)
read back. Detected zone never silently overwrites a
saved preference in `status` output — both are shown.

## Installer/first-boot note

Calamares defaults to zone `Asia/Manila` with geoip
disabled (`packages/dayoos-live/etc/calamares/modules/locale.conf`);
users change it in the installer or afterwards in the
Language Center — the installer never overwrites an
existing user's saved preference (see
`INSTALLER_LOCALIZATION.md`). DST transitions after the
change are handled by tzdb/systemd as usual.
