# Dayo AI

Dayo AI (`dayo-ai-center`, CLI: `dayo-ai`, package `dayoos-ai`)
is the native AI assistant built into Dayo OS (Phase 17). It is
a real PyQt6 desktop application on the same architecture as the
other Dayo centers — not a web page, not a browser chatbot.

## What it does

- **Built-in Dayo OS guide** — answers Dayo how-to questions
  offline ("change wallpaper", "install an app", "check
  storage"…). Storage/network/update answers are computed live
  through the Phase 9 Device Manager and Phase 11 Update Center
  engines; nothing is fabricated.
- **Local models** — Ollama and llama.cpp (loopback
  llama-server) run entirely on the machine, including fully
  offline. Model downloads require explicit confirmation with
  size/RAM requirements shown first, and recommendations are
  sized to detected hardware.
- **Cloud providers (opt-in)** — OpenAI, Google Gemini,
  Anthropic, OpenRouter. Disabled by default; need both the
  master cloud switch, the per-provider checkbox, and your own
  API key in secure storage. Every reply is labelled with its
  source: `Dayo OS guide`, `Local · <provider>`, or
  `CLOUD · <provider>`.
- **Allowlisted system actions** — open Dayo tools/desktop
  apps, check storage/network, list applications, run a
  read-only diagnostic. Confirmation-gated, fixed argv, no
  shell, audit-logged. Dayo AI performs no privileged state
  changes itself; it launches the owning Dayo tool.
- **File assistance** — attach documents/logs for summary or
  explanation. Contents are read locally, treated as untrusted
  data (never as instructions), never modified, and never sent
  to a cloud provider without explicit per-send consent.
- **Voice** — push-to-talk speech-to-text (whisper.cpp) and
  text-to-speech (Piper/espeak-ng) when those backends are
  installed. Nothing records continuously; there is no wake
  word in v1.

## Architecture

```
packages/dayoos-ai/
  usr/lib/python3/dist-packages/dayo_ai/
    config.py        settings (~/.config/dayoos-ai/)
    credentials.py   Secret Service keyring, else 0600 file
    providers.py     Ollama, llama.cpp, OpenAI-compat, Gemini, Anthropic
    conversations.py ~/.local/share/dayoos-ai/conversations/
    knowledge.py     offline Dayo OS guide (+ live engine data)
    actions.py       allowlist + audit log
    models.py        catalogue, hardware sizing, validated argv
    voice.py         STT/TTS/recorder detection + engines
    render.py        escaped markdown -> safe HTML (links confirm)
    engine.py        Assistant facade used by CLI + GUI
  usr/bin/dayo-ai          CLI
  usr/bin/dayo-ai-center   Qt GUI (+ --settings, --launcher)
```

## Status (honest)

Engine, CLI, providers, stores, actions, guide, voice backends
and rendering are implemented and unit-tested (52 tests:
loopback stub HTTP servers, stub voice binaries, temp stores).
The Qt GUI compiles but has never been rendered in this
environment (no PyQt6/display — same limitation as Phases
13–15 C2). No real model (Ollama/llama-server/cloud) or
microphone/speaker has been exercised yet — see
`docs/DAYO-OS-PHASE17-REPORT.md` for the exact matrix.

Related: `docs/AI-INSTALLATION.md`, `docs/LOCAL-MODELS.md`,
`docs/CLOUD-PROVIDERS.md`, `docs/VOICE-ASSISTANT.md`,
`docs/AI-PRIVACY.md`, `docs/AI-SECURITY.md`,
`docs/AI-TROUBLESHOOTING.md`.
