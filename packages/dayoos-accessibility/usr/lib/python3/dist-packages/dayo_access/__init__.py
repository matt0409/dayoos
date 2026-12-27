"""Dayo Accessibility & Inclusive Experience (Phase 23).

Settings are real: applied through KDE config files
(kdeglobals/kwinrc/kaccessrc, via kwriteconfig6 when
present) and real tools (Orca, Piper/eSpeak-NG/Speech
Dispatcher, whisper.cpp, PipeWire/PulseAudio, ydotool/
wtype/xdotool). Every apply is read-back verified and
snapshot for undo. Nothing that needs a microphone,
camera, or screen reader starts without an explicit
user action.
"""

ACCESS_VERSION = "1.0.0"
PACKAGE = "dayoos-accessibility"
