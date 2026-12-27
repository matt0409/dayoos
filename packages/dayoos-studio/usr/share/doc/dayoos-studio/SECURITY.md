# Security, permissions & extensions

- **Workspace isolation**: editor file access is
  confined to the project root; builds/runs execute
  unprivileged with scrubbed environments; clean only
  touches in-project artifacts.
- **Permissions**: declared in dayo.json, validated
  against the SDK whitelist, shown in plain language
  before packaging (flatpak finish-args derived from
  the same declarations).
- **Extensions**: declarative `extension.json`
  manifests (id/name/version/kind/permissions). Install
  requires explicit confirmation and a separate
  permission review. Studio v1 **executes no extension
  code** — manifests are stored for review; any future
  code execution needs its own reviewed phase.
- **Supply chain**: dependency inspection (undeclared/
  missing), license inventory, SPDX SBOM export,
  SHA256SUMS for .deb builds. Vulnerability scanning:
  Studio performs none offline and claims none — feed
  the SBOM to your scanner of choice.
- **Git**: structured argv, credential-bearing remote
  URLs flagged, token-shaped commit messages refused,
  no push operation exists in Studio.
- **AI**: local analysis by default; LLM calls require
  Phase 17 provider configuration plus per-request
  consent; Studio itself uploads nothing.
