# Dayo AI — Local Models

Local inference is the default path: no account, no network,
no per-token cost. Dayo AI supports two local engines:

## Ollama (recommended)

- Detected via `ollama` on PATH; models via `GET /api/tags`,
  chat via `/api/chat` (streaming supported).
- Install/remove is user-confirmed and shows the catalogue
  size/RAM requirement first:
  `dayo-ai models recommend`, `dayo-ai models install <id> --yes`,
  or **Settings → Local models** in the GUI. Nothing downloads
  without `--yes`/dialog confirmation; every fetch is
  audit-logged.
- Installed models list (`ollama list`) is shown in Settings.

## llama.cpp / GGUF

- Dayo AI scans a models directory
  (`~/.local/share/dayoos-ai/models/` by default, configurable)
  for `.gguf` files and shows their sizes.
- "Start llama-server" launches `llama-server` with validated
  argv (port, context, GPU layers). It binds **loopback only**
  by design — refuse-to-bind checks prevent LAN exposure.
- GPU layers are a user setting (0 = CPU). Dayo AI never claims
  GPU acceleration: it reports what you configured, and whether
  the server answers; actual acceleration depends on your
  llama.cpp build/hardware (Vulkan/CUDA/ROCm) and is a host
  verification item.

## Hardware sizing (honest tiers)

Recommendations use *detected* RAM (never guessed) against
catalogue requirements for Q4-class CPU inference:

| RAM | Tier guidance |
|---|---|
| < 4 GB | 1B-class only (e.g. llama3.2:1b); expect slow replies |
| 4–8 GB | 1–3B comfortable (llama3.2:1b/3b, qwen2.5:3b, phi3:mini) |
| 8–16 GB | 4–8B (gemma3:4b, mistral:7b, llama3.1:8b) |
| 16 GB+ | Larger models workable; 32B needs ~24 GB |

VRAM is reported only when a probe actually measures it;
N/A is shown otherwise. Context length, port and GPU layers
are Settings values; the desktop remains stable because
inference lives in a separate server process the user starts —
the Dayo desktop never loads a model in-process.

## Offline behaviour

With Ollama/llama-server running locally, Dayo AI works with
no network at all. With no local engine, OS how-to questions
still answer from the built-in guide; general chat explains
honestly that no model is configured and offers cloud setup.
