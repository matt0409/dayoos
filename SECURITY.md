# Security Policy

## Supported versions

Dayo OS has **no published release yet**. All code in this
repository is a development snapshot (channel: development).
There are no supported release branches to patch yet; security
fixes land on the development branch and ship with the next
build from a verified host.

| Version | Supported |
|---|---|
| 1.0.0 "Aurora" (in development) | No — pre-release, unverified boot |
| (future stable) | To be defined at first verified release |

## Reporting a vulnerability

Please report suspected vulnerabilities privately via
[GitHub Security Advisories](https://github.com/matt0409/dayoos/security/advisories/new)
(affected version, steps to reproduce, impact) — do **not** open a
public issue for undisclosed vulnerabilities. Do **not** include private keys,
passwords, or personal data in reports. Never test against
systems you do not own.

## How Dayo OS handles security-relevant data

- Password hashes are never read by Dayo tools (`/etc/shadow` is
  stat-only at most; a canary test enforces this).
- No credentials, API keys or private signing keys are committed
  to this repository (enforced by tests where applicable).
- Privileged operations require confirmation and administrator
  authentication (pkexec/polkit); firewall changes record the
  previous configuration for rollback.
- Release artifacts are verified with SHA-256 checksums and,
  once a maintainer key exists, detached GPG signatures
  (`tools/sign-release.sh`). A checksum proves a download matches
  the published sums; the signature ties those sums to the
  maintainer — verify both.
- Network activity is never collected or transmitted by Dayo
  tools without explicit user action.

## Hardening summary (implemented)

nftables default-deny inbound (hook 98), signed package archives
only (no `trusted=yes` tolerated silently — the Security Center
flags it), Secure Boot via the Debian-signed shim chain (leave
Secure Boot **enabled**), LUKS available at install time,
automatic security notifications with deduplication (opt-in
timer), and per-component polkit authorization.
