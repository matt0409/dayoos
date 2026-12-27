# Dayo Application Packaging

## DEB (primary, real builds)

```bash
dayo package .                    # → dist/<pkg>_<ver>_all.deb + SHA256SUMS
```

Runs full validation first (errors abort), stages payload:

- entry point → `/usr/bin/<name>` (executable bit set)
- icon → `/usr/share/icons/hicolor/scalable/apps/<icon>.svg`
- desktop entry → `/usr/share/applications/<app-id>.desktop`
- AppStream metainfo → `/usr/share/metainfo/<app-id>.metainfo.xml`
- README → `/usr/share/doc/<pkg>/`

with a generated `DEBIAN/control` (Package from app_id's
last component or `deb_package`; Architecture mapped
x86_64→amd64, aarch64→arm64, any→all; Depends from
`runtime`), then `dpkg-deb --build`. Verified end-to-end
in the Phase 20 test suite (`dpkg-deb --contents` proof).

```bash
dayo install --yes dist/*.deb     # pkexec dpkg -i (refuses without --yes, exit 3)
sudo dpkg -r <package>            # or via App Center
```

## Flatpak (manifest generation)

```bash
dayo package --format flatpak .   # → dist/<app-id>.flatpak.json
```

Generates the manifest (`app-id`, KDE Platform runtime
default `org.kde.Platform` 6.8 — override via
`flatpak_runtime` in dayo.json — `finish-args` from your
declared permissions, simple build module). **Building**
the bundle needs `flatpak-builder` on the host; the SDK
reports `builder_available` truthfully and never claims a
built bundle it did not build. Install/review via Dayo
App Center (Phase 8) once built.

## AppImage (metadata staging)

```bash
dayo package --format appimage .  # → dist/appdir/… desktop/icon/metainfo
```

Stages AppDir metadata; run `appimagetool` on a host that
has it to produce the `.AppImage`. The SDK reports
`appimagetool_available` honestly.

## Integrity & signing (§17)

Every DEB build writes `SHA256SUMS` beside the artifact.
Signing uses the release discipline of Phase 16: keys
never live in the repo or the SDK; publish/sign only with
explicit maintainer approval. Dependency validation =
manifest validation + `dayo doctor` toolchain presence;
there is no download step in `dayo package` (nothing is
fetched, so nothing can be silently substituted).

## Version management

`version` in dayo.json drives the DEB version, metainfo
release, and filenames. Bump it per release; keep
`SHA256SUMS` with the artifact for verification:
`sha256sum -c dist/SHA256SUMS`.
