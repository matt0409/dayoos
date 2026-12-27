# Dayo Universal Application Center — User Guide

The App Center (`dayo-app-center` GUI, `dayo-appcenter` CLI) is Dayo OS's
native software manager. It discovers applications from **real, trusted
sources only** — your APT archives, installed desktop entries, and
Flatpak remotes (e.g. Flathub) — and performs installs, removals, updates
and repairs through the system package managers and the Phase 7
compatibility engine (`dayoos-compat`).

There are no star ratings, download counts or "popular" rankings anywhere
in the App Center: none of the trusted sources above provide trustworthy
numbers, so Dayo does not invent them.

## Compatibility labels — what they actually mean

| Label | Meaning |
|---|---|
| **Verified** | The package is listed in the Dayo OS ISO package lists (`/usr/share/dayoos/package-lists/`) **and** installed on this system. Nothing more is claimed. |
| **Working** | Installed on this system with a launcher entry. Launching itself is not tested by Dayo. |
| **Partial** | The compatibility engine reports partial functionality for this runtime/format (see the detail text). |
| **Experimental** | Research-grade route (currently: macOS/Mach-O identification via Darling). Shown for information; do not rely on it. |
| **Not Tested** | Available from a trusted source, but Dayo has not tested it. |
| **Unsupported** | Cannot run here (e.g. foreign CPU architecture). |

## What's in the App Center

- **Discover** — search across APT and Flatpak; the "Included in this
  Dayo OS image" (Verified) set; queued, one-at-a-time transactions.
  Search results are cached under `~/.cache/dayoos/appcenter/`; when you
  are offline the cache is shown and clearly labelled *stale*.
- **Installed** — every installed application that has a launcher entry,
  with its source (APT/Flatpak) and compatibility label. Uninstalling
  updates the launcher automatically (the package manager owns the
  `.desktop` entry). The App Center deliberately does not execute
  arbitrary `Exec=` strings — launch apps from the Dayo/KDE launcher.
- **Updates** — APT upgradables (`apt list --upgradable`) and Flatpak
  remote updates. An update is reported as done only after the package
  manager confirms success.
- **Repositories** — see/enable/disable APT repositories (one-line and
  deb822 formats) and Flatpak remotes, with signing information
  (`Signed-By:`) where configured.
- **History & Settings** — every transaction (success/failure/cancelled)
  is recorded under `~/.local/state/dayoos/appcenter/`.

## Supported formats (via the compatibility engine)

- **Native Linux** — APT packages and compatible local `.deb` files
  (architecture-guarded: foreign-arch packages are refused).
- **Flatpak** — install/update/remove/repair from configured remotes;
  permissions are shown before install (`flatpak info --show-permissions`).
- **AppImage** — integrity (magic) check, integration into the launcher,
  launch.
- **Windows (`.exe`/`.msi`)** — installed through Wine into isolated
  per-app prefixes, only after explicit confirmation and a malware/
  trust warning. The App Center never auto-executes a downloaded
  installer, and not every Windows program works under Wine — the
  compatibility detail says so.
- **Android (`.apk`)** — installed into a Waydroid container only after
  the Waydroid pre-flight checks pass and you confirm; APKs are
  untrusted by default and the warnings say so.
- **macOS (Mach-O)** — identified and labelled **Experimental** only.
  Dayo does not bypass Apple's licensing terms, and no macOS software is
  bundled.

## Safety model

- Every install/remove/update/repair/change requires **explicit
  confirmation**; there is no silent install, ever.
- System-wide operations require **administrator authentication**
  (polkit, `org.dayoos.appcenter.manage`) — run the CLI via `pkexec`,
  or use the GUI, which prompts.
- Commands are executed as **structured argument lists** (never shell
  strings), package identifiers are validated against strict patterns,
  and only **one transaction runs at a time** (a stale lock left by a
  crashed run is detected and reclaimed).
- Repository additions go through a validated workflow: a strict name,
  an **HTTPS** URI (plain HTTP is refused unless you explicitly confirm
  `--allow-insecure`), and a Dayo-managed file
  (`/etc/apt/sources.list.d/dayo-<name>.list`) that can later be removed
  cleanly. The App Center never adds third-party repositories on its
  own, and never removes files it did not create.
- Cancelling a running transaction terminates the child process for
  real and is recorded in history as `cancelled`.

## CLI reference

```
dayo-appcenter search <term> [--source apt|flatpak|installed]
dayo-appcenter installed | included        # launcher entries / Verified set
dayo-appcenter details --kind apt|flatpak|deb|appimage|macho [--id ID|--file F]
dayo-appcenter updates
dayo-appcenter install --kind apt|flatpak|deb|appimage|wine|apk [--id ID|--file F] [--yes]
dayo-appcenter remove  --kind apt|flatpak --id ID [--yes]
dayo-appcenter update  [--kind apt|flatpak] [--id ID] [--yes]
dayo-appcenter repair  --kind flatpak --id ID [--yes]
dayo-appcenter repos list|enable|disable|add|remove|flatpak-add|flatpak-remove [...]
dayo-appcenter history
dayo-appcenter cache-clear
sudo dayo-appcenter install ...            # or: pkexec dayo-appcenter install ...
```

Interactive runs prompt before acting; `--json` emits machine-readable
output; `--yes` asserts you have read the warnings (privilege checks
still apply).

## Known limitations (v1)

- GUI runtime, real Wine/Waydroid binaries and ISO/VM verification are
  pending a capable host (see the Phase 8 report). Detection is always
  honest: a runtime with no binary installed is reported as absent.
- "Featured/popular" sections are intentionally absent — no trustworthy
  data source exists yet.
- Screenshots/previews are not shown: Dayo has no legitimate screenshot
  source wired up, and stock/fake preview images would be worse than
  none.
