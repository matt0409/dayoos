# Dayo OS Phase 17 — Repository Audit (§1)

Date: 2026-12-27. Scope: repository after Phase 16 merge
(PR #12, `d41ce24`→ merge `d949947`). Question: where does a
native AI assistant integrate without breaking anything?

## As found

- **No AI assistant exists** — `git grep` for
  ollama/llama.cpp/openai/assistant across packages/build/tools/
  docs returns nothing. Greenfield feature, no conflicts.
- Distribution: Debian 13 base, KDE Plasma, Python 3.11+
  PyQt6 centers, apt/dpkg. Sound stack: PipeWire/PulseAudio.
  Notifications: `notify-send` convention (Phases 11/14).
- House pattern per component (Phases 6–15): `packages/dayoos-X/`
  with `debian/` packaging, stdlib engine module under
  `usr/lib/python3/dist-packages/dayo_X/`, CLI `dayo-X`, Qt GUI
  `dayo-X-center` (single-file, Worker QThread, QProcess to open
  sibling tools), polkit only where the engine itself edits
  privileged state, tests in `packages/dayoos-X/tests/`.
- Reusable live-data engines (verified signatures):
  `dayo_devices.engine` (`storage_devices`, `network_interfaces`,
  `memory_info`, `cpu_info`, `gpus`), `dayo_updates.engine`
  (`check_updates`, `overview`), `dayo_perf.engine` (`overview`),
  Dayo Backup/App Center as launch targets. Phase 15 verified
  all cross-APIs resolve.
- ISO integration points (enforced by tests): package dir ↔
  both `build/packages.*.list` entries, `build.sh` strip regex
  enumeration, desktop Exec/Icon resolution, unique binary
  names, SBOM list counts. `dayoos-desktop` meta does NOT list
  feature packages (KDE stack only) — no change needed there.
- Environment limits (unchanged): no PyQt6/display, no
  ollama/llama.cpp/whisper/piper binaries, no keyring daemon,
  no Docker/QEMU. Loopback HTTP works → provider behaviour is
  testable against stub servers; live models/voice/GUI render
  are host-verification items (honest PARTIAL/NOT TESTED).

## Design decisions (safest integration)

1. **New package `dayoos-ai`** following the house pattern;
   `dayo_ai` module (config, credentials, providers,
   conversations, knowledge, actions, models, voice, render,
   engine), `dayo-ai` CLI, `dayo-ai-center` GUI (assistant +
   settings + floating launcher mode). No existing component
   replaced or modified except ISO lists/build regex/SBOM.
2. **Stdlib-only engine** (urllib): no new hard dependencies;
   optional backends (Ollama, llama.cpp, whisper.cpp, Piper,
   espeak-ng, python3-keyring) are *detected*, never assumed.
3. **Local-first privacy posture**: cloud off by default
   (master + per-provider + key gates); attachments need
   per-send consent for cloud; voice push-to-talk only, wake
   word explicitly NOT SUPPORTED (continuous listening
   contradicts Phase 14 mic posture).
4. **No privileged surface**: Dayo AI has no polkit action in
   v1 because it performs no privileged changes — actions
   launch owning tools or read via existing engines. This
   follows Phase 12–15 delegation discipline.
5. **Guide-first routing**: OS how-tos answered by the
   built-in guide with live engine data (storage via statvfs
   on real mounts — the devices engine returns block devices,
   so filesystem usage is computed honestly, not fabricated);
   explicit provider selection bypasses the guide.
6. **Untrusted-output handling**: escaping markdown subset,
   inert links (GUI confirms), attachment delimiters +
   anti-instruction system prompt, validated model IDs and
   conversation IDs, loopback-only llama-server launches,
   audit log for actions/fetches/credential changes.

## Branch note

The brief asks for a dedicated feature branch; Arena sessions
are pinned to `arena/3488905e-dayoos` (same as Phases 12–16),
so Phase 17 lands there as a PR against `main`. Nothing is
published/released.
