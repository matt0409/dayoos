# Phase 20 Audit — Developer Platform, SDK & Application Ecosystem

Date: 2026-12-27 · Base: Phase 19 (`6459ece`, PR #13 stack)
Method: inspected the live repo + probed the sandbox
toolchain before designing. Branch note: this session is
pinned to `arena/3488905e-dayoos`; Phase 20 stacks into
PR #13 like Phases 18–19 (no new branch possible here).

## 1. What the system actually is

- **Base:** Debian 13 "trixie" (primary), amd64 primary.
- **Desktop:** KDE Plasma + SDDM; every Dayo GUI (13 packages)
  is **Python 3 + PyQt6**, single-file apps over stdlib
  engine modules. There is no GTK, Flutter, Tauri, or Rust
  code anywhere in the repo.
- **Packaging today:** native DEBs (debhelper, per-package
  `debian/` dirs), Flatpak via App Center/compat engines
  (incl. `flatpak info --show-permissions` permission
  display), AppImage detected/launched as user files.
  **No AppStream metainfo exists in the repo yet** and no
  `desktop-file-validate`/`appstreamcli` gating.
- **Privileges:** Polkit policies shipped per-package;
  privileged work via pkexec with allowlisted argv.
- **Support engines the SDK must reuse:** Phase 11 updates,
  Phase 19 diagnostics/health (doctor surface), Phase 17 AI
  (read-only), Phase 14 security posture.

## 2. Toolchain probe (sandbox evidence)

Present: python3 3.11, gcc/g++/make, node/npm, dpkg-deb.
Absent: PyQt6 import, Qt6 headers/qmake6/cmake/ninja,
cargo/rustc, go, flatpak, bwrap, appstreamcli, xmllint,
gdb/lldb, notify-send, kreadconfig, xdg-open.
Consequences (honest classifications):
- Python SDK + CLI + templates: fully testable here.
- DEB packaging via dpkg-deb: real builds testable here.
- PyQt6 GUI/workbench + C++ Qt6 template compile: NOT
  TESTED here (compile-only verification, host item).
- Flatpak build / sandbox run: NOT TESTED (flatpak +
  bwrap absent); manifest generation/validation only.
- Rust: scaffold template only, toolchain NOT SUPPORTED
  in base image today.

## 3. Framework/language evaluation (§2–§3 of the brief)

| Option | Verdict | Reason |
|---|---|---|
| **Qt 6 / PyQt6** | **Chosen framework** | Native to the KDE Plasma base; every existing Dayo app already uses PyQt6; accessibility/theme/shortcut support comes from the platform |
| GTK 4 / gtk-rs | Rejected | No GTK stack in the base image; would double the toolkit surface |
| Tauri | Rejected | WebView-based (contradicts "rather than appearing as web pages"), large supply chain, no Dayo integration story |
| Flutter | Rejected | Bundled engine per app, foreign toolkit/theme on KDE, size |
| Python 3 + PyQt6 | **Supported (primary)** | Proven by 13 packages; stdlib SDK needs no compiler |
| C++17 + Qt 6 | Supported (template) | Native compiled path for performance apps; toolchain detected by `dayo doctor`, not bundled |
| Rust | Experimental scaffold | No rustc/cargo in base; template + docs only |
| JavaScript/TypeScript | Not supported for native apps | Evaluated: only via webview stacks (rejected above) |

## 4. Manifest decision (§8)

**AppStream metainfo (`<app-id>.metainfo.xml`) is the
canonical published manifest** — the existing standard the
brief requires preferring. Developers author `dayo.json`
(SDK build/permission config, documented in
APP_MANIFEST_SPECIFICATION.md); `dayo package`/`validate`
generate + validate the AppStream XML and the `.desktop`
entry from it. No second published format is invented.

## 5. Packaging decision (§7)

- **DEB (primary):** generated control + payload staging +
  `dpkg-deb --build`; install/remove via confirmed pkexec.
  Actually buildable/testable in this sandbox.
- **Flatpak:** manifest JSON generation + permission
  mapping + validation; `flatpak-builder` build NOT TESTED
  (absent). App Center remains the install path.
- **AppImage:** metadata/icon/desktop generation only;
  `appimagetool` absent → NOT TESTED.
- RPM: **NOT SUPPORTED** (Debian base).

## 6. Permissions decision (§9)

Declaration model in `dayo.json` → validated (deny-list:
root/sudo/admin/polkit requests are errors) → mapped to
Flatpak args where a real mapping exists (network,
notifications, filesystem scopes, dri, wayland/x11 sockets).
Camera/microphone/bluetooth/location/background are
**declared-only in SDK v1** (validator warns; no invented
Flatpak flags). Enforcement on target: Flatpak sandbox +
Polkit for privileged operations. Revocation: Flatpak
overrides (App Center already surfaces permissions).

## 7. ISO decision (§16)

`dayoos-sdk` joins both package lists — it is Python +
templates + docs (small). Heavy toolchains (gcc/Qt dev,
cargo) are **not bundled**; `dayo doctor` detects and
guides. Workbench + CLI ship enabled; templates live under
`/usr/share/dayoos/sdk/templates/`.

## 8. Integration points (test-enforced)

Package lists (+1 each → counts 119/118), build.sh strip
regex, SBOM regen, Phase 16 count test, README/CHANGELOG/
KNOWN-LIMITATIONS. No live-package hook needed (templates
are payload, not defaults).
