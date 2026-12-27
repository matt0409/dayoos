# Multilingual Dayo AI (Phase 24, §12)

## Intents (real actions, confirmation rules preserved)

The localization engine handles natural-language requests
deterministically first; Dayo AI (Phase 17) is only used
for explanations, never for silent privileged changes:

| Request | Intent | Effect |
|---|---|---|
| "change language to Filipino" | `set_language` | persists chain + applies env/KDE keys |
| "set keyboard to Japanese" | `set_keyboard` | writes layout (jp) |
| "24-hour clock" / "12-hour clock" | `clock24/12` | preference saved |
| "change timezone to Manila" | `set_timezone` | unique IANA match applied; ambiguous → candidates, no change |
| "explain error in Spanish" | `explain` | read-only explanation, **no setting changed** |
| "status" | `status` | read-only overview |

```sh
dayo-lang intent "change language to Filipino"
dayo-lang explain "missing glyph"   # AI text only, if a provider is enabled
```

## Privacy & capability honesty

- `explain_with_ai` reuses the Phase 17 assistant
  (lazy import; unavailable → honest `available: false`
  with built-in status text). No private text is sent to
  any external service by localization code itself; cloud
  use remains governed by Phase 17's consent/provider
  settings, and explanations never change settings.
- Model language support **varies by provider/model** —
  Dayo never assumes equal quality across languages and
  labels the response language as "model default" unless
  a provider confirms otherwise.
- Voice input/TTS language follows Phase 23 engines
  (local Piper/eSpeak/Speech Dispatcher, explicit mic
  only); multilingual *voice* quality per language is
  engine-dependent and NOT TESTED in Phase 24.
- The audit log stores preference *values* (e.g. `fil:en`),
  never user text or translations (§15).

## Accessibility interplay (§14)

Language changes re-point the Center translator and
layout direction immediately; screen-reader announcement
language follows the system language once applied at
next login. Phase 23 settings are untouched.
