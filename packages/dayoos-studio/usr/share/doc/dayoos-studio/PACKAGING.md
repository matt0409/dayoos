# Packaging & publishing

Studio delegates packaging to `dayo_sdk.packaging` and
layers validation on top:

```sh
dayo-studio validate <project>          # manifest/icon/license/entry/desktop
dayo-studio package deb <project> --out dist/
dayo-studio package flatpak <project>   # manifest (validated)
dayo-studio package appimage <project>  # AppDir staging (validated)
dayo-studio sbom <project> --out sbom.json
```

- **.deb**: really built with dpkg-deb (schema-validated
  manifest, generated desktop entry + metainfo,
  SHA256SUMS written). Install-testing stays a separate
  confirmed step (`dayo install` in the SDK).
- **Flatpak / AppImage**: generators write validated
  manifests/staging. The final binaries need
  flatpak-builder / appimagetool; when absent Studio
  says so and never claims a built bundle.
- **Signing/publishing**: not performed by Studio.
  Sign with your own keys through your release process;
  publish validated packages through App Center flows.
- **SBOM**: SPDX-2.3 JSON from declared dependencies.
