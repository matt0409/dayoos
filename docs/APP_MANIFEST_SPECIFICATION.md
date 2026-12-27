# Dayo Application Manifest Specification

Two layers, one standard at the bottom:

1. **`dayo.json`** — the authoring file you write (build
   config + permissions + identity). Validated by
   `dayo validate` / `dayo_sdk.manifest`.
2. **AppStream metainfo** (`<app-id>.metainfo.xml`) — the
   canonical published manifest, *generated* from dayo.json
   by the SDK and installed to `/usr/share/metainfo/`.
   This is the existing freedesktop standard; the SDK does
   not invent a competing published format. The `.desktop`
   entry is likewise generated + validated.

## dayo.json fields

| Field | Required | Notes |
|---|---|---|
| `app_id` | yes | reverse-DNS, e.g. `org.example.MyApp` (letter start, ≥1 dot) |
| `name` | yes | display name |
| `version` | yes | numeric dotted (`1.2.3`) |
| `summary` | yes | one-line description (AppStream summary) |
| `description_long` | recommended | string or list → AppStream description |
| `entry_point` | yes | path to executable source/binary in the project |
| `developer.name` / `.email` | recommended | shown in metainfo + DEB Maintainer |
| `license` | yes | SPDX id (`MIT`, `Apache-2.0`, `GPL-3.0-or-later`, …); unknown ids warn |
| `icon` | recommended | SVG with viewBox, or PNG ≥ 64px (validated) |
| `categories` | no | AppStream categories (`Utility`, `AudioVideo`, `Development`, …) |
| `kind` | no | `gui` (default), `cli`, `service` |
| `architectures` | no | `x86_64`, `aarch64`, `any` (default `x86_64`) |
| `min_dayos_version` | no | minimum Dayo OS version (default `1.0.0`) |
| `runtime` | no | e.g. `{"python3": ">=3.11", "pyqt6": true}` → DEB Depends |
| `dependencies` | no | free-form notes for reviewers/build |
| `permissions` | no | declared permissions (APPLICATION_PERMISSIONS.md) — linted |
| `file_associations` | no | `[{"mime": "text/plain"}]` → MimeType= + metainfo mimetypes |
| `build.command` | no | argv run by `dayo build` (real subprocess, failure propagates) |
| `test.command` | no | argv run by `dayo test` (default: unittest discovery) |
| `deb_package` | no | override DEB package name (default: last app_id component) |

## Validation rules (errors block packaging)

- app_id shape, required fields present, numeric version.
- permission lint errors (deny-list: `root`, `sudo`,
  `admin`, `polkit`, `kernel`, `filesystem:host`, …).
- generated metainfo/desktop must roundtrip-validate.
- icon exists and meets format/size rules.
- entry point exists.

Warnings (review notes, packaging still allowed): unknown
SPDX license, declared-only permissions, broad
`filesystem:home` write, missing icon/developer name.

## Example (from the system-utility template)

```json
{
  "app_id": "org.dayoos.SysInfo",
  "name": "SysInfo",
  "version": "1.0.0",
  "developer": {"name": "Your Name", "email": "you@example.com"},
  "summary": "Reports real system information.",
  "license": "MIT",
  "categories": ["Utility"],
  "icon": "resources/icon.svg",
  "entry_point": "src/main.py",
  "kind": "cli",
  "architectures": ["x86_64"],
  "min_dayos_version": "1.0.0",
  "runtime": {"python3": ">=3.11"},
  "permissions": [],
  "file_associations": []
}
```
