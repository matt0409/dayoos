# Dayo AI — Troubleshooting

Start with `dayo-ai doctor` — it reports provider reachability,
credential backend, hardware, Ollama/llama.cpp presence and
voice backends without printing any secret.

## "no model selected / provider has no model"

- Ollama: is the server running (`ollama serve`)? Is a model
  pulled (`dayo-ai models list`)? Pick one in the model box or
  Settings → Providers → Default model.
- llama.cpp: start llama-server (Settings → Local models →
  Start llama-server) — the provider needs a live server on
  loopback; Dayo AI does not run models in-process.
- Cloud: enable the provider + store a key (below).

## Cloud requests fail / "disabled"

Three independent gates, all must pass: master cloud switch
(Settings → Providers, top checkbox), per-provider Enabled,
stored API key (`dayo-ai key status` shows presence per
provider, backend file vs Secret Service). Test connection in
Settings shows the provider's own error (sanitized).

## Replies look like the guide, not a model

OS how-to questions are intentionally answered by the
built-in guide first (offline, live data). To force a model,
pick it explicitly in the provider combo / `--provider`.

## Attachments refused for cloud

By design: a consent dialog (GUI) or `--yes-cloud-upload`
(CLI) is required per send unless you opted into remembered
consent in Settings → Privacy. Binary files (zip/pdf/exe…)
are never sent; text is capped at 256 KiB (configurable).

## Voice: nothing transcribes / nothing speaks

- `dayo-ai voice status` names the missing piece.
- STT needs whisper.cpp **and** a ggml model path set in
  Settings → Voice; recording needs pw-record/parecord.
- TTS: Piper needs a voice `.onnx` selected; espeak-ng is the
  no-model fallback. "Test speaker" in Settings verifies.
- Microphone indicator: the 🎙 button shows Recording state;
  if it never starts recording, the recorder backend is
  missing (status says which).

## Model download questions

`dayo-ai models recommend` sizes the catalogue to your RAM.
Installs always confirm first (`--yes` CLI / dialog GUI) and
are audit-logged; check disk space before multi-GB pulls.

## Where things are

Config `~/.config/dayoos-ai/`, data
`~/.local/share/dayoos-ai/` (conversations, audit.log,
models). `DAYO_AI_HOME`/`DAYO_AI_DATA` override for tests.
Full architecture: `docs/DAYO-AI.md`.
