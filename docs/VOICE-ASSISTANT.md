# Dayo AI — Voice Assistant

Voice in Dayo AI is **push-to-talk only** and **off by
default**. There is no continuous listening and no wake word
in v1 (openWakeWord was evaluated and deliberately deferred —
see below).

## Backends (detected, never assumed)

| Function | Backends | Requirement |
|---|---|---|
| Speech-to-text | whisper.cpp (`whisper-cli`), Python `whisper` | binary + model file |
| Text-to-speech | Piper (preferred), espeak-ng (fallback) | Piper needs a voice `.onnx`; espeak-ng needs nothing |
| Recording | `pw-record` (PipeWire), `parecord`, `arecord` | any one present |
| Device listing | `pactl` | else "system default" only |

`dayo-ai voice status` / Settings → Voice report exactly what
was found. Missing pieces are named with install hints —
Dayo AI never fakes a transcript or playback.

## Flow

1. Enable voice in Settings → Voice (master checkbox).
2. Press **🎙 Push-to-talk**: recording starts, the button
   shows "⏹ Recording…" — that indicator *is* the
   microphone-active signal.
3. Press again to stop. The local wav is transcribed locally
   (whisper.cpp); the text lands in the message box for your
   review — it is **not** auto-sent.
4. Assistant replies can be spoken with **🔊 Listen**
   (Piper/espeak-ng, local playback only).

Recordings are temporary local files; nothing is uploaded,
ever, by the voice path. Microphone/speaker selection uses
real `pactl` device IDs when pactl exists.

## Wake word: NOT SUPPORTED in v1

`voice.WAKE_WORD.supported == False`. Continuous microphone
capture contradicts Dayo AI's privacy posture (Phase 14
Security Center also treats mic state as user-controlled).
If a future phase adds openWakeWord, it will import an
explicitly enabled, visibly-indicated, locally-processed
detector — not bundled silently.

## Troubleshooting

See `docs/AI-TROUBLESHOOTING.md` (voice section).
