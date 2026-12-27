# Dayo Universal Runtime Manager

Manage the compatibility environments Dayo OS supports — each in its own
module, with its own state, logs and troubleshooting. A runtime is only
ever shown as **installed/working when its binary is present and verified**
on your machine; otherwise the manager lists exactly what is missing.

```
Dayo Universal Runtime Manager (Qt GUI) ─┐
dayo-compat (CLI) ───────────────────────┼─► dayo_compat engine ─► Linux (apt/Flatpak/AppImage/DEB)
Settings / Dolphin actions ──────────────┘                      ├─► Windows (Wine prefixes)
                                                                ├─► Android (Waydroid)
                                                                └─► macOS (Darling) — EXPERIMENTAL
```

State lives under `~/.local/share/dayoos/compat/<runtime>/`. Health is a
list of named checks (never a percentage score).

## Linux runtime (native — highest priority)

- **Repository packages:** use Discover/apt as usual; the manager surfaces
  Flatpak updates and problems.
- **Flatpak:** list/install/remove/update/repair via the real `flatpak`
  CLI (Flathub remote is configured by the ISO hook).
- **DEB files:** inspect package metadata with `dpkg-deb` and an
  architecture guard (foreign-arch packages are refused with an explanation
  instead of breaking the system). Installation is system-wide and needs
  administrator rights:
  `pkexec dayo-compat linux install-deb --file ./app.deb --yes`
- **AppImages:** recognised by their ELF+`AI` magic (never by extension),
  integrated into a managed pool with a `.desktop` launcher, runnable when
  FUSE (`/dev/fuse`) is available.

```bash
dayo-compat status
dayo-compat linux list
dayo-compat linux updates
dayo-compat linux install --app org.kde.okular
dayo-compat linux deb-info --file ./app.deb
dayo-compat linux appimage-info --file ./App.AppImage
```

## Windows runtime (Wine)

Each Windows app gets an **isolated Wine prefix** under
`~/.local/share/dayoos/compat/windows/prefixes/<name>/` with a profile:

| Profile | Meaning |
|---|---|
| `default` | 64-bit prefix, stock settings |
| `desktop` | 64-bit, desktop-app oriented |
| `gaming` | 64-bit + esync/fsync enabled (Proton itself is user-managed via Steam/umu) |
| `legacy` | 32-bit prefix for older installers |
| `custom` | 64-bit starting point, tweak via Wine config tools |

```bash
sudo apt install wine64   # or WineHQ's packages, your choice
dayo-compat windows create-prefix --name myapp --profile desktop
dayo-compat windows run-installer --prefix myapp --installer ~/Downloads/setup.exe
dayo-compat windows launch --prefix myapp --target ~/.local/share/dayoos/compat/windows/prefixes/myapp/drive_c/myapp.exe
```

> ⚠️ Windows executables can install drivers/services inside the prefix
> and may contain malware. The manager shows this warning and requires
> explicit confirmation before any `.exe`/`.msi` runs — installers are
> never executed silently (including from Dolphin: the file-manager action
> only opens the manager). Per-prefix logs land in `<prefix>/logs/`.
> **Not every Windows program will work** — check ProtonDB for games and
> expect anti-cheat/DRM/kernel-driver software to usually fail.

Uninstalling a Windows app: remove it inside its prefix with Wine's own
uninstaller (`wine uninstaller` in the prefix), or delete the whole prefix
from the manager (confirmation-gated, deletes all its data).

## Android runtime (Waydroid)

Pre-flight checks first — kernel **binder/ashmem** devices, a **Wayland**
session, and GPU vendor (NVIDIA proprietary drivers commonly black-screen).
The manager refuses with reasons instead of half-initialising.

```bash
sudo apt install waydroid     # Ubuntu 26.04 archive / Debian trixie-backports / official repo
pkexec dayo-compat android init --yes          # vanilla image (no GAPPS bundled)
pkexec dayo-compat android start --yes          # waydroid-container.service
dayo-compat android install-apk --file ~/Downloads/app.apk   # confirmation + warning
```

Google Play Services are proprietary and **not bundled**: the default image
is vanilla, and apps requiring GMS will not work. On x86_64, ARM-only APKs
need a translator (also not bundled — proprietary). Only install APKs from
trusted sources; Android apps can reach your shared home folder.

## macOS runtime (Darling) — EXPERIMENTAL — LIMITED COMPATIBILITY

Research module only. Dayo can detect a Darling binary, read `darling
status`, and identify Mach-O files — it never runs macOS binaries
automatically and bundles no Apple components. Most GUI applications do
not work under Darling today; see <https://www.darlinghq.org/>.

## Troubleshooting

| Symptom | Check |
|---|---|
| Runtime “not installed” | The dashboard check names the missing binary/package — install that, then re-check |
| AppImage won’t run | `dayo-compat linux appimage-info` (FUSE line) |
| DEB refused | Architecture guard message from `deb-info` |
| Wine installer fails | `<prefix>/logs/install-*.log`; try the `legacy` (32-bit) profile for old installers |
| Waydroid black screen | NVIDIA GPU check in `dayo-compat android status`; use integrated GPU/Wayland |
| APK installs but app crashes | Often missing GMS (vanilla image) or ARM-only APK on x86_64 |
