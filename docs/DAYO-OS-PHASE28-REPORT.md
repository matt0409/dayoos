# Dayo OS Phase 28 Report — Application Development Studio & Visual App Builder

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos`
(stacked in PR #16 after Phases 26–27) · Implementation
commit `271a1ce` · Audit: `docs/DAYO-OS-PHASE28-AUDIT.md`.

**Overall Dayo OS release status: NOT READY** (unchanged:
C1 no ISO build/boot evidence, C2 GUIs never rendered,
H1–H3 unverified). Phase 28 adds the development studio;
it does not change the release blockers.

## Delivered: `dayoos-studio`

`dayo_studio` engine (proc, config, audit, sdkaccess,
workspace, designer, editor, buildrun, packaging, deps,
gitops, extensions, aiassist, engine) + `dayo-studio`
CLI + `dayo-studio-center` GUI (Welcome, Explorer &
Editor, Designer, Build & Output, Packaging, Git, AI
tabs) + desktop entry/icon + debian packaging + 11 docs
+ 63 tests. **Full regression: 802/802** (739 prior + 63
new; tools suite incl. updated Phase 16 counts 127/126).

### What is real (proven in-sandbox)

- **Reuse-first delegation** to the Phase 20 SDK
  (`sdkaccess`, labelled by source): template listing/
  creation, manifest validation, metainfo/desktop
  generation, permission whitelist + flatpak args,
  build/test/run/clean ladder, .deb packaging, doctor.
- **Project creation**: 12 SDK templates delegated;
  3 Studio visual templates (basic, settings, file
  utility) created with placeholders substituted and UI
  regenerated so checksums ship consistent. Duplicate
  destinations refused.
- **Visual designer**: versioned `design.json`
  (documented format in `docs/DESIGNER.md`), 11 component
  types, parent nesting with cycle validation, hierarchy
  tree, properties editing. Codegen emits compiling
  PyQt6 `src/ui_<window>.py`; USER-block preserved;
  outside-block manual edits trigger a refusal (force =
  `.bak` kept); `src/main.py` never regenerated. Proven
  by compile + round-trip + conflict tests.
- **Editor/workspace**: root-confined read/write (escape
  refused), exclusions, bounded search, py_compile
  diagnostics, AST outline, honest formatting (black
  when present, labelled tidy otherwise).
- **Build/run**: SDK ladder executed (compileall proven
  end-to-end on created projects); console entries run
  supervised unprivileged with scrubbed env; GUI entries
  without a display are refused with an explanation —
  nothing simulated.
- **Packaging**: layered validation (SDK manifest + icon/
  license/entry/desktop steps); **real .deb built in the
  sandbox** via dpkg-deb (`mycoolapp_1.0.0_all.deb` +
  SHA256SUMS inspected); Flatpak manifest and AppImage
  staging generated and reported as such; SPDX-2.3 SBOM
  from declared deps; license inventory.
- **Dependencies/permissions**: AST import scan
  (stdlib/local/platform/third-party classified),
  undeclared/missing detection, SDK permission review in
  plain language.
- **Git**: real repos exercised (init/status/add/commit/
  log/branch) against system git; confirmations required;
  token-shaped messages refused; credential URLs flagged
  and scrubbed from output; no push/pull/force operations
  exist.
- **Extensions**: manifest validation (id/kind/SDK
  permissions), install requires confirmation + separate
  permission review, toggle persisted, `executes_code`
  carries an explicit "not run" warning.
- **AI assistance**: local AST explanation, build-error
  classification, permission reviews, unittest skeletons
  (explicit skips), component snippets — all reviewable
  text, nothing applied or executed. LLM path delegates
  to Phase 17 only with explicit consent.
- **Audit**: config/audit under XDG with 0600/0700 perms;
  secret-shaped content scrubbed (test-proven).

## Status labels

| Area | Status |
|---|---|
| Studio engine + CLI (all subsystems above) | IMPLEMENTED |
| Project creation (SDK + visual templates) | IMPLEMENTED |
| Designer model + codegen + manual-edit protection | IMPLEMENTED |
| Confined editor services (diagnose/outline/search/format) | IMPLEMENTED |
| Build/test/run delegation + console supervision | IMPLEMENTED |
| .deb packaging via dpkg-deb | IMPLEMENTED |
| Flatpak manifest / AppImage staging | PARTIALLY IMPLEMENTED (final binaries need absent tools; never claimed built) |
| CMake/Meson/Cargo/Gradle/Flutter builds | NOT IMPLEMENTED in sandbox (toolchains absent; detection + SDK delegation ready for machines that have them) — reported honestly, never simulated |
| Studio GUI (all tabs incl. canvas drag/edit) | IMPLEMENTED BUT NOT HARDWARE-TESTED (compile-checked only; no PyQt6/display in sandbox; canvas is a labelled preview) |
| Extension code execution | NOT IMPLEMENTED in v1 (declarative manifests only — by design, documented) |
| LLM explanation via Phase 17 | PARTIALLY IMPLEMENTED (consent-gated delegation; no provider configured here — NOT TESTED live) |
| Signing / publishing | NOT IMPLEMENTED (no keys/infrastructure; never fabricated) |
| Debugger integration | NOT IMPLEMENTED (no bundled debugger; external tools work on the same files) |
| ISO integration (lists/SBOM/counts/launcher entry) | IMPLEMENTED (127/126) |
| ISO build/boot/fresh-install verification | NOT TESTED (no Docker/QEMU/KVM in sandbox) |

## Known limits & risks

- GUI interaction paths (canvas clicks, dialogs, worker
  threads) are compile-checked, not exercised; first
  desktop-session run should smoke-test the Designer and
  Run/Stop flows.
- Designer layout is absolute geometry (small-window
  apps by design); responsive layouts remain hand-written
  in `main.py`.
- `dayo.json` `kind` vocabulary is the SDK's
  (`gui|cli|service`) — Studio surfaces SDK validation
  errors verbatim rather than inventing its own.
- Template `design.json` window titles stay template
  defaults; project name lives in the manifest/main UI
  text (documented behaviour).
- SBOM versions are NOASSERTION from the build lists
  (pre-build SBOMs, Phase 16 pattern).

## Verification evidence

- `dayoos-studio` 63/63; full regression **802/802**.
- Manual CLI proof: template creation → validate OK →
  SDK compileall build OK → SDK tests pass → **real
  .deb produced and inspected** → Flatpak manifest-only
  honesty → git init/add/commit/log/branch on a real repo.
- Secret sweep clean; binaries committed 100755.

## Next

Phase 29 (per roadmap) or user direction. PR #16 carries
Phases 26+27+28 stacked; merge order and the still-open
release blockers (C1 ISO/boot, C2 GUI rendering) remain
the critical path to a shippable Dayo OS.
