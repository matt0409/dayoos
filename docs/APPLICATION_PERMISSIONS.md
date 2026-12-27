# Dayo Application Permissions & Sandboxing

Apps declare what they need in `dayo.json` (`permissions`).
The SDK lints declarations (least privilege), maps the
mappable ones to Flatpak sandbox arguments, and refuses
privilege-escalation requests. Enforcement on target
systems: **Flatpak sandbox (bubblewrap)** for packaged
apps + **Polkit** for specific privileged operations.
Third-party apps never obtain administrator rights
automatically — there is no API for it.

## Permission catalog

| Permission | Flatpak mapping | Notes |
|---|---|---|
| `network` | `--share=network` | internet/LAN access |
| `notifications` | `--talk-name=org.freedesktop.Notifications` | desktop notifications |
| `filesystem:home` | `--filesystem=home` | ⚠ broad write — lint warns; prefer narrower |
| `filesystem:home:ro` | `--filesystem=home:ro` | read-only home |
| `filesystem:xdg-documents` | `--filesystem=xdg-documents` | ~/Documents |
| `filesystem:xdg-download` | `--filesystem=xdg-download` | ~/Downloads |
| `filesystem:xdg-pictures` | `--filesystem=xdg-pictures` | ~/Pictures |
| `filesystem:xdg-music` | `--filesystem=xdg-music` | ~/Music |
| `filesystem:xdg-videos` | `--filesystem=xdg-videos` | ~/Videos |
| `gpu` | `--device=dri` | GPU rendering |
| `wayland` | `--socket=wayland` | display socket |
| `x11` | `--socket=x11` | legacy fallback (prefer wayland) |
| `camera`, `microphone`, `bluetooth`, `location`, `background` | — | **declared-only in SDK 1.0**: validator warns; no sandbox flags invented; reviewed at catalog time |

## Deny-list (validation errors)

`root`, `sudo`, `admin`, `polkit`, `kernel`, `host`,
`filesystem:host`, `filesystem:/` — refused with the
reason. Privileged operations belong to Polkit actions
the *system* defines (like Dayo's own
`org.dayoos.maintenance.*`), never to app requests.

## Review, revocation, audit

- **Review:** `dayo validate` prints every permission and
  its mapping/warning; catalog listing requires this
  output to be clean of errors.
- **User-visible:** Flatpak shows permissions at install;
  Dayo App Center exposes them per app
  (`flatpak info --show-permissions`, Phase 8).
- **Revocation:** `flatpak override --reset <app-id>`
  (or per-permission overrides) — user's choice, no SDK
  involvement needed.
- **Audit:** privileged system actions through Polkit are
  logged by the OS; SDK validation/packaging runs are
  local and reproducible from the project files.

## Sandboxed execution where available

DEB-installed native apps run unsandboxed as the user
(the Dayo desktop model); Flatpak builds run under
bubblewrap with exactly the declared finish-args. The SDK
generates the Flatpak manifest with those args
(`dayo package --format flatpak`); building the bundle
needs flatpak-builder on the build host — the SDK reports
`builder_available: false` honestly when absent instead
of claiming a bundle.

AppArmor/SELinux: Dayo's base is Debian (AppArmor
available upstream); the SDK does not ship confinement
profiles in v1 — Flatpak's bubblewrap sandbox is the
third-party confinement story, documented here rather
than half-built.
