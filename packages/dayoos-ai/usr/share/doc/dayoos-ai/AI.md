# Dayo AI

Dayo AI (`dayo-ai-center`, CLI: `dayo-ai`) is the native AI
assistant built into Dayo OS (Phase 17). It is local-first:

- **Built-in Dayo OS guide** — answers Dayo how-to questions
  offline, with live storage/network/update data from the Dayo
  Device Manager and Update Center engines. No model needed.
- **Local models** — Ollama and llama.cpp (loopback server) run
  entirely on this machine. Downloads require confirmation with
  size/RAM requirements shown first.
- **Cloud providers (opt-in)** — OpenAI, Google Gemini,
  Anthropic and OpenRouter, only after you enable them and
  store your own API key (Secret Service/keyring or an
  owner-only 0600 credential file). The UI always shows whether
  a reply came from local, cloud, or the built-in guide.
- **Allowlisted actions** — open Dayo tools or read real system
  info, confirmation-gated and audit-logged. Dayo AI never runs
  arbitrary commands.
- **File assistance** — attach files for summary/explanation;
  contents are treated as untrusted data, read locally, and
  never sent to a cloud provider without explicit consent.
- **Voice** — push-to-talk only (whisper.cpp / Piper /
  espeak-ng when installed). No continuous recording, no wake
  word in v1.

Full documentation: `docs/DAYO-AI.md`, `docs/AI-INSTALLATION.md`,
`docs/LOCAL-MODELS.md`, `docs/CLOUD-PROVIDERS.md`,
`docs/VOICE-ASSISTANT.md`, `docs/AI-PRIVACY.md`,
`docs/AI-SECURITY.md`, `docs/AI-TROUBLESHOOTING.md` in the Dayo
OS repository.
