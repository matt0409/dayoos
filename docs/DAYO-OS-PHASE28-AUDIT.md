# Dayo OS Phase 28 Audit — Application Development Studio & Visual App Builder

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos` (session
branch; PRs stack per phase) · Base: Phase 27 in PR #16.

## 1. Real stack (verified in-repo)

- **Base**: Debian 13 trixie, KDE Plasma, Qt6/PyQt6,
  Python 3 stdlib engines, DEB packaging (dpkg-deb),
  App Center (Phase 8) consumes AppStream metainfo +
  DEBs/Flatpaks.
- **Phase 20 SDK (`dayoos-sdk`)** — already substantial:
  - 12 templates under `usr/share/dayoos/sdk/templates/`
    (basic/advanced-python-qt, settings-app, file-manager,
    media-app, system-utility, developer-tool,
    notification-app, background-service, ai-app,
    cpp-qt-basic, rust-basic),
  - `dayo.json` manifest validation (`manifest.py`:
    app_id/version/license/kind/permissions lint),
    metainfo + desktop-entry generation,
  - **real builds**: `project.build` (build.command →
    Makefile → compileall), `project.test`,
    `project.run_project`, `project.clean`,
  - **real packaging**: `packaging.build_deb`
    (dpkg-deb), `build_flatpak_manifest`,
    `stage_appimage_metadata`, sha256sums,
  - permissions whitelist + flatpak finish-args,
    `doctor` tool/runtime checks, `dayo` CLI.
- **Phase 17 AI (`dayo_ai`)**: provider-gated assistant;
  Studio AI features are local AST/analysis first, LLM
  explanation optional and consent-gated.

## 2. Sandbox reality (probed 2026-12-27)

| Capability | Sandbox | Consequence |
|---|---|---|
| `git`, `dpkg-deb`, `gcc/g++`, python3 | present | real git ops + real .deb builds testable |
| PyQt6, KDE/display | absent | GUI compile-checked only; generated Qt code py_compile-proven |
| cmake/meson/cargo/gradle/flutter | absent | builders capability-gated (argv + honest refusal; project.build delegates when tools exist on a dev machine) |
| flatpak-builder, appimagetool | absent | manifests/staging generated + validated; final binaries NOT built here |
| black/ruff | absent | formatting = honest "tidy" (whitespace) + py_compile diagnostics; black used when present |
| VS Code/VSCodium | not in ISO, not bundled | editor is a native QPlainTextEdit surface over real files (no 100 MB bundle); external editors remain usable via file paths |

## 3. Design decisions

1. **Reuse-first**: creation/build/test/run/package/
   validate delegate to `dayo_sdk` lazily (dev-tree
   fallback path), labelled by source. Studio adds what
   Phase 20 lacks: workspace/file-tree/search services,
   the visual designer + codegen with manual-edit
   protection, run/stop supervision, dependency/license
   inspection, git operations, extensions, AI code
   assistance, and the Studio GUI.
2. **Designer sync model**: `design.json` (versioned,
   documented) is the layout source of truth. Codegen
   writes `src/ui_<window>.py` (generated, checksum
   sidecar `.dayo-generated.json`) and **never** touches
   `src/main.py`. Regeneration preserves the marked
   USER region verbatim; if the generated file's hash no
   longer matches its checksum (manual edits), generation
   refuses unless forced — and forcing backs up first.
   Visual previews are labelled previews, never presented
   as the running app.
3. **Editor**: native text surface + engine services
   (confined read/write inside the project root, project
   search, py_compile diagnostics, AST outline). No
   bundled VS Code; opening files in external editors is
   the user's choice via path.
4. **Build/run safety**: projects run unprivileged with
   cwd=project and a scrubbed environment (no sudo vars);
   run supervision supports stop; clean removes only
   in-project artifacts (build/, dist/, __pycache__).
5. **Packaging honesty**: .deb really builds via SDK
   when dpkg-deb + valid manifest exist; Flatpak/AppImage
   produce validated manifests/staging only (tools
   absent here) — never "published", never fake-signed.
6. **Git safety**: structured argv; credential-bearing
   remote URLs refused/scrubbed; no force-push operation
   exists; commit needs explicit confirm + message.
7. **Extensions**: manifest-declared (id/permissions/
   entry template), install requires permission review,
   installed as data under the Studio extensions dir.
   Extension *code execution* is NOT IMPLEMENTED in v1 —
   declarations are validated, nothing runs.
8. **AI privacy**: AST-based explanations are local;
   LLM text goes through Phase 17 only when a provider
   is configured and the user asks; project files are
   never uploaded by Studio itself; AI output is always
   reviewable text (snippets/skeletons), never applied
   silently.

## 4. Deliverables

Package `dayoos-studio` (`dayo_studio` modules: proc,
config, audit, workspace, designer, editor, buildrun,
packaging, deps, gitops, extensions, aiassist, engine),
CLIs `dayo-studio` + GUI `dayo-studio-center` (Welcome/
Projects, Explorer, Editor, Designer, Build & Run,
Problems/Output, Packaging), 3 studio visual templates +
Phase 20's 12 discovered dynamically, desktop+icon,
debian packaging, 10 docs, ~42 tests, ISO lists + SBOM +
Phase 16 counts (126→127 / 125→126).
