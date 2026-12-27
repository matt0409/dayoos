# Speech-to-Text (Dictation)

Local-first dictation via whisper.cpp (`whisper-cli`) or
Python `whisper`, with a local model file. **Nothing is
sent to any cloud service**, and the microphone is never
opened silently.

## Flow (explicit every time)

1. You press Dictate / run `dayo-access stt dictate --yes`
   (confirmation is the start action; without it: rc 3).
2. A bounded recording (default 10 s, max 120 s) runs via
   the first present recorder: `pw-record` (PipeWire) →
   `parec` (PulseAudio) → `ffmpeg` → `arecord`, while the
   GUI shows a recording indicator and the audit log
   records start (counts only).
3. Whisper transcribes **locally**. The recording is
   **deleted immediately afterwards** unless you enabled
   "keep recordings" in settings.
4. Text insertion: with `--insert` (and ydotool/wtype/
   xdotool present) text is typed into the focused
   window; otherwise the text is **returned** and Dayo
   says so — insertion is never claimed falsely.
   Transcripts never enter the audit log.

```bash
dayo-access stt status                       # engines/models/recorders
dayo-access stt transcribe ~/voice-memo.wav  # existing file, local
dayo-access stt dictate --seconds 15 --yes --insert
```

Microphone/sink selection: Dayo uses the system default
source (PipeWire/PulseAudio default). Per-device mic
pickers beyond the system default are NOT IMPLEMENTED in
v1; use your sound settings to choose the default device.

Models: place whisper models under
`~/.local/share/dayoos/accessibility/whisper-models/` or
`~/.local/share/whisper/` (obtained via App Center
guidance); Dayo downloads no models silently.

## Testing status

Argv shapes, the full record→transcribe pipeline against
fake runner binaries, recording deletion, and
no-transcript-in-audit are tested. Real microphone +
whisper accuracy: **NOT TESTED** (sandbox has neither).
