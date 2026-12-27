# Dayo OS release policy

## Channels

- **Stable** (`DAYOOS_CHANNEL=stable` in `build/build.conf`): the only
  channel the project publishes. Update Center advertises Stable only.
- Testing/Development channels are documented as *future* ideas in the
  architecture plan; they are **not** advertised or implemented until
  a separate publishing infrastructure exists.

## Versioning

`VERSION` (repo root) is the version source (e.g. `1.0.0`). The build
adds a build id: the 12-char git commit when built via `build-iso.sh`,
otherwise the UTC date. `out/release-manifest.json` records product,
version, build id, channel, architecture, distro/suite, kernel, git
commit, ISO size and SHA-256.

## Publication gate

Publishing is manual-only (Phase 12 policy):

- Tag pushes build artifacts but **never publish** a release.
- A release is published only by running the GitHub Actions workflow
  with `publish_release=true` (workflow_dispatch input) — an explicit
  human action by the maintainer.
- Nothing in this repository auto-publishes a stable release.

## Integrity

SHA-256 proves a download matches the published checksum; it does not
by itself prove the source is trustworthy. Verify checksums from a
trusted copy, and see the audit for the signing roadmap (Secure Boot
chain: Debian-signed shim/GRUB from the archive pool). No claim of a
verified Secure Boot boot is made until it is tested on a capable host.

## What is never committed

ISO images (`*.iso`, `out/` are gitignored) and release binaries. The
source zip workflow artifact is for source inspection, not end-user
installation.
