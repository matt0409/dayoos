# Installing Dayo AI

Dayo AI ships as the `dayoos-ai` package and is part of the
Dayo OS ISO build (both `build/packages.trixie.list` and
`build/packages.resolute.list` include it, and `build/build.sh`
builds every `packages/dayoos-*/debian/control` directory into
local .debs like the other Dayo components). On an installed
Dayo OS it arrives with the system; there is nothing separate
to download for the assistant itself.

## Dependencies

Hard (in `debian/control` Depends):

- `python3 (>= 3.11)`, `python3-pyqt6` — the GUI, same as every
  other Dayo center
- `dayoos-devices`, `dayoos-updates`, `dayoos-performance` —
  live-data engines reused by the guide/actions (no duplicated
  hardware/state logic)

Suggested (`Recommends`/`Suggests`): `espeak-ng` (TTS fallback),
`pipewire-utils` (`pw-record`), `pulseaudio-utils` (`parecord`,
`pactl`). These are in the Debian archive.

## Optional external backends (not bundled)

Installed by the user, detected at runtime, never required for
the guide/actions to work:

- **Ollama** — from ollama.com (not in the Debian archive).
  `dayo-ai doctor` reports whether it is present.
- **llama.cpp** (`llama-server`/`llama-cli`) — from upstream
  releases; Dayo AI manages GGUF files and loopback launches.
- **whisper.cpp** (`whisper-cli`) + a ggml model, or the Python
  `whisper` CLI — for speech-to-text.
- **Piper** + a voice model — for natural text-to-speech
  (espeak-ng works without a model).
- **python3-keyring** with a running Secret Service (GNOME
  Keyring/KWallet) — preferred credential backend; without it
  Dayo AI uses an owner-only 0600 credentials file.

## Verify

```
dayo-ai doctor          # providers, hardware, voice, backends
dayo-ai providers       # availability per provider (no secrets shown)
dayo-ai ask "how do I update Dayo OS?"
```

`dayo-ai doctor --json` emits the same report for tooling.
