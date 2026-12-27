# Dayo AI — Privacy

## Defaults (privacy-first)

- Cloud master switch **OFF**; every cloud provider
  individually **OFF**; no API keys stored.
- Voice **OFF**; push-to-talk only; no wake word.
- Attachments-to-cloud consent: ask every time.
- Retention: keep all conversations (in your data dir) until
  you delete them or set a policy.

## Where data lives

| Data | Location | Notes |
|---|---|---|
| Settings | `~/.config/dayoos-ai/config.json` | No secrets |
| API keys | Secret Service (keyring) **or** `~/.config/dayoos-ai/credentials.json` (0600, dir 0700) | Backend shown in Settings/doctor |
| Conversations | `~/.local/share/dayoos-ai/conversations/*.json` (dir 0700) | Retention policies apply |
| Audit log | `~/.local/share/dayoos-ai/audit.log` (0600) | Actions/providers; never key material |
| Local models | Ollama store / `~/.local/share/dayoos-ai/models/` | GGUFs you placed there |

## What leaves the machine

- **Local provider selected:** nothing. Requests go to
  127.0.0.1 only.
- **Built-in guide:** nothing.
- **Cloud provider selected by you:** the conversation
  context (bounded by the context-messages setting), your
  message, and — only with explicit consent — attachment
  contents. The UI labels this CLOUD before you send.
- **Voice:** nothing; STT/TTS are local binaries.

## Your controls

- Disable cloud entirely (master switch) at any time.
- Delete keys (`dayo-ai key delete`, Settings) — immediate.
- Retention: keep-all / last-N / max-age-days, plus one-click
  delete-all conversations (confirmation-gated, audit-logged).
- Export conversations as Markdown only on request.
- Attachment consent can be per-send; the "remember" option
  is opt-in and reversible in Settings → Privacy.
