# Dayo OS Phase 17 — Dayo AI Report (§15)

Date: 2026-12-27. Branch `arena/3488905e-dayoos` (Arena-pinned;
see audit note). Base: Phase 16 merged (`d949947`).

## 1. Features implemented

- **Native assistant window** (`dayo-ai-center`): conversation
  sidebar (list/search/new/delete/export), chat bubbles with
  provider/model/source chips, markdown rendering (escaped,
  code-highlighted, links confirm before opening), copy,
  edit-&-resend, regenerate, Listen (TTS), streaming replies
  with Stop, attachments with cloud-consent dialog,
  push-to-talk voice button with recording indicator,
  system-actions picker (confirmation-gated), keyboard
  shortcuts (Ctrl+N/F/Enter/,/Esc), accessible names.
- **Settings center** (same window, Settings tab): Providers
  (master cloud switch, per-provider enable/endpoint/default
  model, API-key store/delete, connection test), Local models
  (hardware summary, recommendations, consented Ollama
  install/remove, GGUF list + llama-server launch), Voice
  (backend statuses, language, model paths, devices, test),
  Privacy (consent policy, retention, delete-all, audit log).
- **Floating launcher** (`dayo-ai-center --launcher`, opt-in
  autostart toggle in Settings → Privacy).
- **CLI** (`dayo-ai`): ask/chat/providers/doctor/models
  (list/recommend/install/remove/gguf)/key
  (set/delete/status)/conversations/actions/voice/audit.
- **Offline Dayo OS guide**: how-to answers grounded in real
  Dayo components; storage/network/update/voice/model answers
  computed *live* from Phase 9/11/13 engines (verified in CLI
  smoke: real `statvfs` figures, real provider statuses).
- **Allowlisted actions**: 10 open-actions (fixed argv,
  resolved binaries, confirmation, audit) + 4 read-only info
  actions. No shell, no arbitrary commands, no privileged
  changes by Dayo AI itself.

## 2. Native desktop integration

PyQt6 window matching the other Dayo centers (Worker threads,
QProcess launches to sibling tools), KDE desktop files
(Assistant + Settings entries), hicolor SVG icon, `notify-send`
conventions respected via existing centers, light/dark via
system palette. No web UI anywhere.

## 3. Local AI engine selected

**Ollama** (primary: `/api/tags`, `/api/chat`, streaming) and
**llama.cpp llama-server** (OpenAI-compatible `/v1`, loopback
only). Detection is by binary/server reachability; absence is
reported honestly. ONNX Runtime/LocalAI evaluated and not
adopted for v1 (llama.cpp covers GGUF local inference with
loopback HTTP; adding stacks without a host to verify them
would be speculative).

## 4. Supported local models

Curated Ollama catalogue (11 entries, 1B–32B) with published
download sizes and RAM requirements; hardware-tiered
recommendations from *detected* RAM; consented install/remove
(`ollama pull/rm` validated argv); GGUF discovery + validated
llama-server argv (port/context/GPU-layers; loopback enforced;
GPU acceleration never claimed — it's a user setting).
**Status: PARTIAL** — catalogue/argv/detection tested against
stubs; no real pull/inference run (no Ollama/llama.cpp here).

## 5. Cloud providers integrated

OpenAI, OpenRouter (OpenAI-compatible, SSE streaming), Google
Gemini (`x-goog-api-key` header), Anthropic (`x-api-key` +
version header). Triple-gated (master switch OFF default →
per-provider OFF default → stored key required), endpoints
configurable, connection test + model listing, sanitized
errors, CLOUD labelling everywhere.
**Status: PARTIAL** — wire protocols proven against loopback
stub servers incl. auth-header placement and 401 handling;
no real provider called (no keys/network here).

## 6. Voice functionality status

Push-to-talk STT (whisper.cpp CLI / Python whisper), TTS
(Piper with model / espeak-ng fallback), recording
(pw-record/parecord/arecord), pactl device listing — all
detection + argv + parse paths implemented and stub-tested.
**Wake word: NOT SUPPORTED** (by design; no continuous
listening). **Status: PARTIAL** — no real mic/speaker/model
exercised (binaries absent here).

## 7. Native OS actions supported

Open: App Center, Settings, Files, Terminal, System Monitor,
Backup, Security Center, Update Center, Device Manager,
Performance Center. Info: check storage (real statvfs),
network status (Phase 9 data), list applications (real
.desktop scan), read-only system diagnostic (Phase 13 data).
All confirmation-gated where launching, audit-logged.
**Status: PARTIAL** — logic + launcher injection tested;
real launches await a desktop (C2).

## 8. Security and privacy controls

Secret Service (keyring) preferred credential store with
0600-file fallback (backend always disclosed); keys never
logged/printed/in-URL (test-enforced); cloud + attachment
consent gates; untrusted-attachment delimiters + anti-
instruction system prompt; escaped markdown rendering with
confirm-before-open links; validated model/conversation IDs;
loopback-only llama-server; 0600 audit log; retention +
delete-all conversations. **Status: PASS for implemented
controls** (52 tests); live credential-daemon behaviour is a
host item.

## 9. Hardware requirements

Assistant itself: any Dayo desktop (Python3/PyQt6).
Local models: tiered by detected RAM (see
`docs/LOCAL-MODELS.md`): 1B needs ~2 GB RAM min; 3B ~3.5 GB;
7–8B ~7 GB; 32B ~24 GB. Below-tier machines get honest
"not enough RAM" verdicts + cloud option. VRAM reported only
when actually probed.

## 10. Dependencies added

Hard: none beyond existing Dayo stack (`python3-pyqt6`,
`dayoos-devices/updates/performance` — the latter two already
ISO components). Suggested: `espeak-ng`, `pipewire-utils`,
`pulseaudio-utils` (Debian archive). External/optional,
detected not bundled: Ollama, llama.cpp, whisper.cpp/Piper,
python3-keyring. No pip installs at runtime; engine is
stdlib-only (urllib).

## 11. Files created or modified

Created: `packages/dayoos-ai/` (4 modules + 8 engine modules,
CLI, GUI ~1400 lines, desktop entries, icon, debian packaging,
52 tests), `docs/DAYO-AI.md`, `docs/AI-INSTALLATION.md`,
`docs/LOCAL-MODELS.md`, `docs/CLOUD-PROVIDERS.md`,
`docs/VOICE-ASSISTANT.md`, `docs/AI-PRIVACY.md`,
`docs/AI-SECURITY.md`, `docs/AI-TROUBLESHOOTING.md`,
`docs/DAYO-OS-PHASE17-AUDIT.md`, this report.
Modified: `build/packages.trixie.list`,
`build/packages.resolute.list`, `build/build.sh` (strip
regex), `release/*.spdx.json` (regenerated),
`tools/tests/test_phase16_release.py` (SBOM counts),
`README.md`, `CHANGELOG.md`, `docs/KNOWN-LIMITATIONS.md`.
No existing component's behaviour changed.

## 12. Tests executed and results

**286/286 PASS** same-tree: prior 234 (backup 25, live 10,
compat 18, appcenter 18, devices 20, installer 15, updates 20,
performance 32, security 39, tools 37) + **52 new Dayo AI**
(config defaults, credential modes/leak checks, 5-provider
stub-HTTP protocol tests incl. streaming/auth/errors, engine
guide/cloud-gate/consent/attachment/vision/regenerate/edit,
conversation CRUD/search/retention, action allowlist +
confirmation + audit, model catalogue/injection-guards/
recommendations, voice stub-binary STT/TTS/record/devices,
render escaping, knowledge routing, source hygiene).
CLI smoke-exercised live (guide answers with real storage
data, providers, key flow, actions, doctor).
ISO/boot/GUI-render: NOT TESTED (C1/C2 unchanged).

## 13. ISO integration status

`dayoos-ai` added to both build lists + build.sh strip regex;
build loop (`packages/*/debian/control`) picks it up
automatically; SBOMs regenerated (trixie 116 / resolute 115
components; system-integration tests enforce parity and pass).
No ISO built (no Docker/QEMU here — C1). **Status: PARTIAL**
(wiring complete + test-enforced; artifact unverified).

## 14. Git branch and commit identifiers

Branch `arena/3488905e-dayoos`; base `d949947` (Phase 16
merge, PR #12). Phase 17 commit = this branch's HEAD at PR
time (see `git log`; report does not self-reference).
No tag, no release, nothing published.

## 15. Known issues and unfinished work

- GUI compiled + logic-tested, **never rendered** (C2 class):
  first host smoke may surface layout/widget defects.
- No real Ollama/llama.cpp inference, model pull, or GPU
  path exercised. Cloud providers stub-proven only. Voice
  backends stub-proven only; no mic/speaker tested.
- Image attachments: sent only for vision-hinted model names;
  PDF/document text extraction not implemented (binary note).
- Gemini/Anthropic streaming not implemented (single-shot;
  UI still shows progress state honestly).
- Regenerate/edit do not re-send original attachments.
- Wake word NOT SUPPORTED by design. ONNX Runtime/LocalAI
  not adopted in v1.
- **Overall Dayo OS status remains NOT READY** (C1 first
  ISO build/boot/install; C2 GUI smoke; H1 arm64; H2 Secure
  Boot; H3 live enforcement) — Phase 17 changes none of
  those gates, positively or negatively.
