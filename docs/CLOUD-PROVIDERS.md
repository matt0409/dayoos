# Dayo AI — Cloud Providers

Cloud providers are **opt-in** and use *your* API keys with
*your* accounts. Dayo OS ships no keys and cannot charge
anything to anyone.

## Providers

| Provider | Endpoint (configurable) | Default model | Notes |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` | Bearer auth, SSE streaming |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` | Bearer auth, SSE streaming |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta` | `gemini-2.0-flash` | Key in `x-goog-api-key` header (never URL) |
| Anthropic | `https://api.anthropic.com/v1` | `claude-3-5-haiku-latest` | `x-api-key` + version header |

Endpoints and default models are editable in **Settings →
Providers** (also `~/.config/dayoos-ai/config.json`).

## Enabling (three deliberate steps)

1. **Master switch** — Settings → Providers → "Enable cloud
   providers" (or Privacy semantics documented in
   `docs/AI-PRIVACY.md`). Default: OFF.
2. **Per-provider checkbox** — default OFF for every cloud
   provider.
3. **Your API key** — stored via the credential store
   (Secret Service/keyring preferred; owner-only 0600 file
   fallback). `dayo-ai key set <provider>` reads it hidden;
   it is never printed, logged, or committed.

With any step missing, requests fail closed with a clear
message; local providers and the guide keep working.

## Transparency

- The Assistant header shows provider status and a red
  **CLOUD** banner whenever a cloud provider is selected.
- Every stored reply records provider + model + source kind;
  exports include them.
- Attachments are never sent to cloud without explicit
  per-send consent (dialog lists file names + provider);
  "remember consent" is a separate opt-in checkbox.
- System prompt and file contents go to the provider you
  selected — that is inherent to cloud inference; choose
  local for anything sensitive.

## Testing a connection

Settings → Providers → "Test connection / list models" runs
the provider's status probe and lists models. Errors are
sanitized (HTTP status + provider message; your key never
appears in error text). Usage/billing data is whatever the
provider's own dashboard shows — Dayo AI does not invent
usage figures.
