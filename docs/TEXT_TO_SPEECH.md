# Text-to-Speech

Local engines, detected in order (or chosen explicitly):

| Engine | Invocation | Notes |
|---|---|---|
| Piper | `piper --model <voice>.onnx --length-scale …` → WAV → `paplay`/`aplay` | offline neural voices; **no pitch control** (reported) |
| eSpeak-NG | `espeak-ng -v <voice> -s <wpm> -p <pitch> -a <vol>` (`-f -` stdin for long text) | voices via `--voices=en` |
| Speech Dispatcher | `spd-say -w -r <offset> -p <offset>` | system speech service |

All invocation is argv-only (no shell): spoken text
cannot inject commands. Rate/pitch/volume are clamped to
each engine's real ranges. Voices are listed from what
actually exists (Piper model dirs, eSpeak voice list,
Dayo's managed dir).

## Voices: install/remove (managed only)

```bash
dayo-access tts status
dayo-access tts voices
dayo-access tts voice-install https://…/en_US-lessac-medium.onnx --yes
dayo-access tts voice-remove en_US-lessac-medium.onnx --yes
```

Installs download the `.onnx` (+`.json` config if present)
into `~/.local/share/dayoos/accessibility/piper-voices/`
with a manifest; removal deletes **only** manifest-listed
files and refuses anything else. Size cap 200 MB. The URL
is user-supplied (https, or file:// locally); Dayo bundles
no voices and downloads nothing silently. Installed
voices then work fully offline.

## Testing status

Argv construction (clamps, length-scale math, stdin mode)
and the full install/remove cycle (file://) are tested.
Audible output on real hardware: **NOT TESTED** (no engine
or audio device in the sandbox).
