# Dayo Developer FAQ

**Is there a submission service/portal?**
Not yet — and deliberately not an unrestricted one.
SDK 1.0's gate is local: `dayo validate` must pass clean
(permission lint, manifest, icon), then a maintainer
reviews the package + source before any catalog listing
(Phase 14/16 release discipline). Signing requires
maintainer-held keys; the SDK generates SHA256SUMS and
never stores private keys.

**Which language should I pick?**
Python + PyQt6 for most apps (fastest to a Dayo-shaped
result; every shipped Dayo app is built this way). C++
Qt6 when you need compiled performance. Rust is an
experimental scaffold (no toolchain in base image yet).
JavaScript/native-webview stacks are not supported for
Dayo apps.

**Can my app run as root / sudo?**
No — by design. Use Polkit-protected system operations
only where the OS defines them; third-party apps never
gain administrator rights automatically.

**DEB or Flatpak?**
DEB builds natively today (`dayo package`). Flatpak
manifests are generated with your declared permissions
mapped to sandbox args; building the bundle needs
flatpak-builder on your host, and App Center is the
install/review path. Pick Flatpak when untrusted code or
tight sandboxing matters.

**Where do permissions get enforced?**
Flatpak (bubblewrap sandbox) for Flatpak builds; the
SDK's lint + catalog review for everything. `camera`,
`microphone`, `bluetooth`, `location`, `background` are
declared-only in SDK 1.0 (validator warns).

**My build "succeeded" but nothing was built?**
It couldn't have: `dayo build` propagates the real exit
code. Run `dayo doctor` — the usual cause is a missing
toolchain (qt6-base-dev/cmake for C++, python3-pyqt6
for GUI runs).

**Mac/Windows developer?**
Develop on any Linux host with the same toolchain
(`dayo doctor` works anywhere the SDK is installed);
test OS integration (notifications, Plasma settings,
packaging installs) on Dayo itself or a VM.

**How do updates work for my app?**
Bump `version` in dayo.json, rebuild, re-validate. The
Update Center handles OS components; app distribution
channels are a maintainer-reviewed process (no silent
auto-publish). Report security issues privately to the
maintainers before public disclosure.
