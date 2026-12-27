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

## Versioning strategy (Phase 16)

Dayo OS follows Semantic Versioning (`MAJOR.MINOR.PATCH`) for
releases, with a per-major codename (1.0.0 = "Aurora") and the
build channel stamped in every manifest. The repo-root `VERSION`
file is the single source for the numeric version; the git commit
is the build id. Pre-release identifiers (e.g. `1.0.0-dev`) may be
used in notes and manifests, but ISO file names keep the plain
SemVer core (`dayoos-1.0.0-<arch>.iso`) for checksum simplicity —
the manifest's `channel` + `build_id` fields carry the rest.

Channels, honestly: **development** is the only channel the
project operates today. *testing* (pre-release validation builds
published for testers) and *release-candidate* become real only
once a host-verified ISO exists; *stable* additionally requires
the Phase 15 quality gates to pass. A development build must
never be labelled stable.

## Signing

Detached GPG signatures over `SHA256SUMS` and
`release-manifest.json` via `tools/sign-release.sh` (maintainer
key, offline). No key material in the repository, ever. Until
the maintainer key exists and signs a build, releases are
checksum-verified only and must be described exactly that way.

Release preparation (Phase 16) does **not** publish anything:
no tag is pushed and no GitHub release is created without the
maintainer's manual `publish_release=true` workflow run after
host verification.
