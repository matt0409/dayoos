# Accessibility Troubleshooting

Start with `dayo-access doctor` (what tools exist) and
`dayo-access status` (what Dayo believes is set).

| Symptom | Likely fix |
|---|---|
| Setting "applied" but nothing changes | Some KDE settings need app restart or re-login (results say so); check the per-setting `detail` and `verified` fields |
| high_contrast refused rc1 | No contrast look-and-feel detected — install the breeze high-contrast package via App Center, then retry |
| Text size didn't change in an app | App caches fonts; restart it. GTK apps read fonts via their own settings — set there too |
| Screen reader "not installed" | `orca` package via App Center; enable writes autostart only if you ticked it |
| TTS silent | `tts status` shows engine presence; piper needs paplay/aplay for playback (WAV path is reported honestly otherwise) |
| Voice install refused | Needs `--yes`; URL must end `.onnx` (https or file://) |
| Dictation rc3 | Deliberate: add `--yes` (your explicit start action). No engine/model → `stt status` explains what's missing |
| Mono/balance errors | pactl missing (install pipewire-pulse/pulseaudio-utils) or no default sink |
| OSK keys do nothing | No injector (ydotool needs its daemon running; wtype/xdotool absent) — clipboard fallback copies text instead, labelled in the status line |
| Sticky/pointer settings seem ignored | PARTIAL by design: honouring varies by session (Wayland vs X11) and per-device overrides — verify in System Settings |
| Profile import rejected | Validation is strict (unknown keys/ranges rejected whole-file) — fix the file or export a fresh one from a known-good profile |
| Everything reset | `dayo-access reset` restores defaults; `undo` rolls back the last apply (snapshots under the data dir) |

Still stuck: `dayo-access history` shows what Dayo did
(actions only, never secrets/transcripts) — include it
(without personal data) in bug reports.
