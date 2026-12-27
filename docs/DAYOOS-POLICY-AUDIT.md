# Dayo OS — Firmware & Proprietary-Payload Policy Audit

**Owner decision (2026-12-27, approved):** detect/user-install for
GAPPS, WineHQ and Steam; bundle no proprietary payloads beyond distro-archive
components. This audit records what that means for the ISO package lists.

## 1. Firmware in the current package lists

Both lists (`build/packages.trixie.list`, `build/packages.resolute.list`)
carry distro firmware so Wi-Fi/GPU/audio work out of the box:

| Package(s) | Debian 13 component | Ubuntu 26.04 component* | Notes |
|---|---|---|---|
| `linux-firmware` / `firmware-linux-free` | main / main | main (restricted mirror in some pockets) | Free firmware bundle |
| `firmware-misc-nonfree`, `firmware-iwlwifi`, `firmware-realtek`, `firmware-atheros`, `firmware-brcm80211`, `firmware-mediatek` | nonfree-firmware | restricted | Vendor firmware blobs |
| `firmware-amd-graphics`, `firmware-intel-graphics`, `firmware-intel-misc`, `firmware-nvidia-graphics`, `firmware-sof-signed` | nonfree-firmware | restricted | GPU/audio firmware |
| `intel-microcode`, `amd64-microcode` | nonfree | restricted | CPU microcode updates |
| `fwupd` | main | main | Firmware update daemon (fetches vendor payloads at runtime) |

\* Verify exact pockets per release with `tools/check-distro-packages.sh`
(it reports candidate versions; pocket is shown by `apt-cache policy`).
These components exist in both distributions specifically to permit
redistribution of the firmware on install media under the vendors’ distro
terms. **Action before any public ISO release:** confirm the then-current
Debian/Ubuntu redistribution terms for the exact pockets shipped and record
the check in the release notes. No firmware binary is hand-copied into this
repository.

## 2. Proprietary payloads — NOT bundled (detect/user-install only)

| Payload | Policy | Rationale |
|---|---|---|
| Google Apps (GAPPS) for Waydroid | User installs; Dayo defaults to the vanilla Waydroid image | Google apps licensing forbids pre-bundling/redistribution on uncertified devices |
| WineHQ (winehq-stable) | Not bundled; the compatibility manager detects distro `wine`/`wine64` if present and guides the user to WineHQ’s own installer/repo | Avoids third-party repo trust + packaging duplication; Wine itself (LGPL) may come from the distro archive in a later phase |
| Steam / Proton | Not bundled; manager detects a user-installed Steam and offers Proton/umu guidance | Steam client is proprietary and Valve-distributed |
| ARM translation for Android-on-x86 (libhoudini et al.) | Not bundled | Proprietary; ARM-only APK support is a documented limitation |
| Windows/macOS/Android applications | Never bundled | User-supplied, per their own licences/EULAs |
| Darling | Research only; nothing shipped | GPLv3 obligations + experimental maturity; no promise made |

## 3. Trademark notes

- **Ubuntu (if adopted):** Dayo may describe itself as “based on Ubuntu”;
  it must not use Ubuntu trademarks/logos or imply Canonical endorsement.
  The installer/ISO must carry Dayo branding only.
- **Debian:** “Debian” marks are used descriptively (“based on Debian”);
  no endorsement implied.
- Dayo OS name/logo are the project’s own (MIT-licensed repo; see LICENSE).

## 4. Open legal-review items before a public release

1. Re-confirm firmware pocket redistribution terms for the exact suite built.
2. Confirm `fwupd` LVFS vendor firmware flow needs no extra Dayo obligations.
3. Review Calamares/KDE/Wine/Borg package licences as shipped by the chosen
   distro (all are distro-packaged; Dayo adds no relicensed copies).
4. This file is an engineering policy record, not legal advice.
