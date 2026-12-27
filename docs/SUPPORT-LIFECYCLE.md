# Dayo Support & Lifecycle Policy

The Lifecycle tab (`dayo-maintenance lifecycle`) shows
only facts read from the running install: Dayo version,
kernel version, base distro and version, update channel
actually configured, last successful update, snapshot
capability, architecture, and upgrade notes. Nothing is
assumed from a release name.

## Support policy (binding summary)

- Dayo releases track **Debian stable** (currently Debian
  13 "trixie"). Ubuntu 26.04 ("resolute") builds exist as
  an experimental spike and are **not** the default base;
  they carry no upgrade guarantee.
- Security and bug fixes ship through the Update Center
  as upstream (Debian) publishes them, for the suites
  configured on the install.
- Each major Dayo version is supported until the following
  major release is stable, plus **6 months** of security
  fixes thereafter. After that window the install should
  move to the next major (below).
- Critical/high blockers from QA (see
  KNOWN-LIMITATIONS.md) keep a release labelled
  `development`; Dayo does not label experimental builds
  "stable".

What Dayo does **not** do: display end-of-support calendar
dates, "years of updates" promises, or support channels
that are not configured on the install. If a date is not
in this policy, no Dayo tool will invent one.

## Channels

The only channel exposed is the one the Update Center is
actually using on this install (its `settings.channel` +
configured apt suites). Development builds default to the
`development` channel (see `build/build.conf`).

## Upgrading between majors

1. Back up and verify (`dayo-maintenance verify-backups`).
2. Check Health Center — fix critical items first.
3. Follow the release notes for the target major: they
   state whether in-place upgrade is tested or a fresh
   install + restore is required. Debian-to-Debian
   major upgrades follow upstream's documented sequence;
   Dayo does not promise an untested in-place path.

## End of life & migration

When a major leaves support: keep security updates flowing
by upgrading to the supported major (above), or stay on
the final point release knowingly — the Lifecycle tab will
keep showing the same facts (version, channel, last
update), and the `end_of_support` notification category
exists for the day a major is past its window per this
policy. Your data remains yours regardless: backups made
with the Backup Manager restore on any supported install.

## Versions on this install

```bash
dayo-maintenance lifecycle     # everything the GUI shows, as JSON
cat /etc/os-release            # Dayo identity (hook 99 branding)
uname -r                       # running kernel
```
