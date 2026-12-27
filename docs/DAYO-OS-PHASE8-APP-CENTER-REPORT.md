# Dayo OS Phase 8 — Universal Application Center: Completion Report

**Date:** 2026-12-27 · **Branch:** `arena/3488905e-dayoos` ·
**Base:** PR #4 merge `42eac28` (Phase 7 compat `a7d1ded` on `main`)
**Status:** Implemented and unit/CLI-verified in the sandbox. ISO rebuild,
VM boot and GUI runtime verification still pending a capable host (below).
This report ends Phase 8; Phase 9 does not start without approval.

## What was built

`dayoos-appcenter` — a real native software manager (no demo, no fake
marketplace) layered on the existing foundation and the Phase 7
compatibility engine:

- **Engine** (`dayo_appcenter/engine.py`, ~1030 lines): discovery from
  real sources only — installed `.desktop` entries (user entries shadow
  system ones, `NoDisplay`/non-Application filtered), APT metadata via
  `apt-cache pkgnames/show` + `dpkg-query`, Flatpak via `flatpak search`
  / `list` / `remote-ls --updates` / `info --show-permissions`.
  One-at-a-time transactions under a PID lockfile with stale-lock
  reclamation; structured-argv execution with a `select`-based streaming
  runner (real cancellation, %-progress forwarding); JSONL history at
  `~/.local/state/dayoos/appcenter/`; catalog cache at
  `~/.cache/dayoos/appcenter/catalog.json` served offline but labelled
  `stale`. Repository manager: parses one-line + deb822 sources with
  signing status, toggles entries in place, adds only Dayo-managed
  `dayo-<name>.list` files (strict name, HTTPS unless explicitly
  confirmed otherwise), removes only files it created; Flatpak remotes
  https-only.
- **CLI** (`dayo-appcenter`): `search`, `installed`, `included`,
  `details`, `updates`, `install`, `remove`, `update`, `repair`,
  `repos …`, `history`, `cache-clear`; interactive confirmation or
  `--yes`; `--json` output.
- **GUI** (`dayo-app-center`, PyQt6): Discover (Verified set + search +
  queue), Installed, Updates, Repositories, History & Settings tabs in
  the Dayo palette (midnight `#05091B`, Electric Blue `#087BFF`, Cyan
  `#35D8FF`, Violet `#A34BFF`); background `QThread` worker so one
  transaction runs at a time; details dialog with permissions and
  warnings. The GUI deliberately never executes arbitrary `Exec=`
  strings — it directs the user to the desktop launcher.

## Honest-data rules (no fabrication)

- No star ratings, download counts, popularity or verification badges:
  no trusted source provides them, so they do not exist in the UI.
- Compatibility labels state exactly what was checked: **Verified** =
  package listed in the Dayo ISO package lists *and* installed (the
  lists are now shipped into the image at
  `/usr/share/dayoos/package-lists/` by `build.sh`); **Working** =
  installed with a launcher entry (launch untested); **Not Tested**,
  **Unsupported** (foreign arch), **Partial**/**Experimental** (from the
  compat engine, incl. Mach-O/Darling identification).
- No "Featured/Popular" section (no reliable data source yet) and no
  screenshots (no legitimate screenshot source wired up) — both
  documented as known limitations rather than faked.

## Package formats actually supported

APT (install/remove/upgrade via `apt-get`), Flatpak (install/remove/
update/repair from configured remotes), local `.deb` (compat engine,
architecture-guarded), AppImage (compat engine integrate/launch),
Windows `.exe`/`.msi` (compat Wine prefixes, confirmation + malware
warning, never auto-executed), Android `.apk` (compat Waydroid,
pre-flight + confirmation), Mach-O (identified, Experimental only — no
Apple licensing bypass, nothing bundled). Proprietary payloads
(GAPPS/WineHQ/Steam/libhoudini) remain detect/user-install only.

## Security protections

Confirmation required before every mutation (`ConfirmationRequired`
checked *before* the privilege check); administrator rights via
pkexec/polkit (`org.dayoos.appcenter.manage`, `auth_admin_keep`);
strict identifier validation (`validate_package_name`) refusing shell
metacharacters before any command runs; structured argv only — no
`shell=True`, no string concatenation into commands; transaction lock
prevents concurrent package-manager conflicts; repository additions
HTTPS-only by default and confined to Dayo-managed files; Flatpak
permission transparency before install; nothing is auto-executed from
untrusted sources; OS security protections are never disabled; history
records successes, failures and cancellations with output tails.

## Files created / modified

Created: `packages/dayoos-appcenter/` — engine, `__init__`, CLI, GUI,
18 tests, `debian/` (control/rules/compat 13/changelog/install),
desktop entry, SVG icon, polkit policy, shipped user guide
(`APP-CENTER.md`); `docs/APP-CENTER.md`; this report.
Modified: `build/packages.trixie.list` + `build/packages.resolute.list`
(+`dayoos-appcenter`), `build/build.sh` (ship package lists into the
rootfs; strip-regex gains `appcenter`), `.github/workflows/build-iso.yml`
(app-center test step), `docs/DAYO-OS-ARCHITECTURE-PLAN.md` (status note).

## Dependencies added

Runtime: `python3 (>= 3.11)`, `dayoos-compat` (Phase 7), `polkitd`,
`python3-pyqt6`. No new external dependencies; no proprietary payloads.

## Tests performed (sandbox, 2026-12-27)

- **App Center unit tests: 18/18 pass** — stub `apt`/`apt-cache`/
  `flatpak`/`dpkg-query` recording invocations, real `dpkg-deb`
  fixtures, temp apt-root for repository editing: desktop parsing/
  shadowing, apt search/show incl. foreign-arch Unsupported, invalid
  identifier refusal, confirmation-before-privilege ordering,
  upgradable parsing, cache-stale fallback, Verified-set narrowness,
  lock contention + stale-PID reclaim, history success/failure,
  cancel-actually-terminates, repo parse/toggle/add/remove lifecycle,
  local-DEB guards.
- **Regression: compat 18/18, backup 25/25, installer 7/7 — all pass.**
- **CLI smoke vs the sandbox's real system data:** `included` honestly
  empty on this non-Dayo host (desktop ids ≠ package names; the label
  stays conservative), `installed`/`search`/`details` returned real
  data (e.g. bash 5.2.15-2+b13, amd64, "Not Tested"), `repos list`
  parsed the real deb822 sources with signing status, unconfirmed
  install refused (exit 1, nothing executed), `--yes` install correctly
  demanded administrator privileges.
- GUI + CLI symbol audit: every `ac.*`/`compat.*` reference resolves in
  the engines. GUI is `py_compile`-clean only — PyQt6 is unavailable in
  the sandbox.

## Build / ISO integration status

Wired but **not yet built here**: `dayoos-appcenter` added to both
package lists, `build.sh` ships the package lists into the rootfs and
strips the meta-package name from the archive list, CI gains the test
step. The sandbox has no Docker/debootstrap/xorriso/QEMU, so no ISO was
rebuilt or boot-tested this phase; GitHub Actions remains disabled for
the owner account (remote CI incl. the distro-package checker has still
never run). Real Wine/Flatpak/Waydroid binaries, GUI runtime behaviour,
real install/remove/update transactions and VM tests remain pending a
capable host — exactly as with Phase 7.

## Commits

Branch `arena/3488905e-dayoos`, base `origin/main` `42eac28` (PR #4
merge). Phase 8 commit ID: recorded in the accompanying PR (this report
is committed with the code it describes).

## Remaining limitations / recommended next phase

1. **Verification debt (highest priority):** on a Docker/QEMU host —
   build both ISOs, boot live + installed VM, run the GUI, perform real
   install/remove/update transactions (APT, Flatpak, local DEB,
   AppImage, Wine, Waydroid), and confirm launcher integration and
   `liveuser` removal end-to-end. Enable GitHub Actions to run CI.
2. Desktop-id → owning-package mapping (via dpkg file ownership) would
   widen the Verified set beyond exact id==package matches, honestly.
3. Trademark/legal pass before any public release (Dayo OS policy doc).
4. Then Phase 9 (per plan: remaining update/branding completeness),
   subject to approval. Phase 9 does not start here.
