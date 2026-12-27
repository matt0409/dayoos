# Hearing Accessibility

## Visual alerts (real)

Desktop notifications with configurable duration
(`notify-send --expire-time`), urgency, and persistence —
including a one-press test alert. Screen **flash** is
attempted only when a KWin scripting bus is genuinely
detected (session bus + qdbus); otherwise the result says
flash is unavailable instead of faking it.

```bash
dayo-access hearing test-alert
```

## Audio shaping (real, via pactl)

- **Mono**: loads a `module-remap-sink` (`dayo-mono`,
  1 channel) at user level and tracks the module index
  for clean unload; select it as your output.
  `dayo-access hearing mono on|off`
- **Balance**: per-channel `set-sink-volume L% R%`.
- **Volumes**: output and microphone levels (clamped).

All through PipeWire/PulseAudio `pactl` argv; absent
pactl → honest error guiding to App Center packages.

## Captions (honest)

Automatic continuous speech captioning is **NOT
IMPLEMENTED** — Dayo ships no live-ASR caption stream and
claims none. The supported path is on-demand local
dictation (`SPEECH_TO_TEXT.md`): transcribe a clip or
dictate, locally, whenever you choose.

## Notifications behaviour

Cognitive tab controls spacing/focus-mode suppression for
Dayo-generated notifications (see
`ACCESSIBILITY_CENTER.md`); system notifications from
other apps follow their own settings.
