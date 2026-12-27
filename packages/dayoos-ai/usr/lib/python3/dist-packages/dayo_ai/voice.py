"""Voice support for Dayo AI (Phase 17): push-to-talk only.

Honesty rules enforced here:
- Nothing records until the user presses push-to-talk.
- Backends are detected, never assumed; absence is reported.
- Speech-to-text via whisper.cpp (or the Python whisper CLI) when
  installed with a model; text-to-speech via Piper when installed
  with a voice, else espeak-ng when present.
- Wake word: NOT supported in v1 (continuous listening is off by
  design). openWakeWord was evaluated and deliberately not bundled.
- Recordings are local temp files; nothing is uploaded anywhere.
"""

import shutil
import subprocess
from pathlib import Path

WAKE_WORD = {
    "supported": False,
    "reason": ("Wake-word listening is not implemented: Dayo AI "
               "never records continuously. openWakeWord was "
               "evaluated and deferred; use push-to-talk instead."),
}

_STT_CANDIDATES = ["whisper-cli", "whisper-cpp", "whisper"]
_TTS_PIPER = "piper"
_TTS_FALLBACK = "espeak-ng"
_REC_CANDIDATES = ["pw-record", "parecord", "arecord"]


class VoiceError(Exception):
    pass


def _which(name):
    return shutil.which(name)


def stt_status():
    for name in _STT_CANDIDATES:
        binary = _which(name)
        if binary:
            flavor = "whisper.cpp" if "whisper" in name and \
                name != "whisper" else ("OpenAI whisper (Python)"
                                         if name == "whisper"
                                         else "whisper.cpp")
            return {"available": True, "backend": name,
                    "binary": binary, "flavor": flavor,
                    "detail": f"{flavor} found ({binary})"}
    return {"available": False, "backend": "", "binary": "",
            "flavor": "",
            "detail": "no speech-to-text backend found "
                      "(install whisper.cpp + a model; see "
                      "docs/VOICE-ASSISTANT.md)"}


def tts_status(piper_voice=""):
    piper = _which(_TTS_PIPER)
    if piper:
        ready = bool(piper_voice) and Path(piper_voice).is_file()
        return {"available": True, "backend": "piper",
                "binary": piper, "flavor": "Piper (neural)",
                "model_ready": ready,
                "detail": ("Piper + voice model configured" if ready
                           else "Piper found but no voice model "
                                "selected in Dayo AI Voice settings")}
    espeak = _which(_TTS_FALLBACK)
    if espeak:
        return {"available": True, "backend": "espeak-ng",
                "binary": espeak, "flavor": "espeak-ng",
                "model_ready": True,
                "detail": "espeak-ng found (basic robotic voice)"}
    return {"available": False, "backend": "", "binary": "",
            "flavor": "", "model_ready": False,
            "detail": "no text-to-speech backend found "
                      "(install piper/espeak-ng)"}


def recorder_status():
    for name in _REC_CANDIDATES:
        binary = _which(name)
        if binary:
            return {"available": True, "backend": name,
                    "binary": binary,
                    "detail": f"recording via {binary}"}
    return {"available": False, "backend": "", "binary": "",
            "detail": "no recorder found (install pipewire-utils "
                      "(pw-record) or pulseaudio-utils (parecord))"}


def voice_status(config=None):
    voice_cfg = (config or {}).get("voice", {}) or {}
    return {
        "enabled": bool(voice_cfg.get("enabled", False)),
        "stt": stt_status(),
        "tts": tts_status(voice_cfg.get("piper_voice", "")),
        "recorder": recorder_status(),
        "wake_word": dict(WAKE_WORD),
        "language": voice_cfg.get("language", "en") or "en",
    }


def list_devices(kind="source"):
    """Microphone/speaker enumeration via pactl when available.
    Returns an explicit unavailable marker instead of inventing
    devices."""
    pactl = _which("pactl")
    if not pactl:
        return {"available": False, "devices": [],
                "detail": "pactl not found; showing 'system default'"}
    keyword = "sources" if kind == "source" else "sinks"
    try:
        proc = subprocess.run([pactl, "list", keyword, "short"],
                              capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "devices": [],
                "detail": f"pactl failed: {exc}"}
    devices = []
    if proc.returncode == 0:
        for line in (proc.stdout or "").splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                devices.append({"id": parts[1].strip(),
                                "label": parts[1].strip()})
    return {"available": True, "devices": devices,
            "detail": f"{len(devices)} device(s) via pactl"}


def _recorder_argv(binary_name, wav_path, device=""):
    name = Path(binary_name).name
    if name == "pw-record":
        argv = ["pw-record"]
        if device:
            argv += ["--target", device]
        return argv + [str(wav_path)]
    if name == "parecord":
        argv = ["parecord"]
        if device:
            argv.append(f"--device={device}")
        return argv + [str(wav_path)]
    if name == "arecord":
        argv = ["arecord", "-f", "cd"]
        if device:
            argv += ["-D", device]
        return argv + [str(wav_path)]
    raise VoiceError(f"unsupported recorder: {binary_name}")


def start_recording(wav_path, device=""):
    """Start recording (push-to-talk). Returns the Popen handle."""
    status = recorder_status()
    if not status["available"]:
        raise VoiceError(status["detail"])
    path = Path(wav_path)
    if path.suffix != ".wav":
        raise VoiceError("recording path must end in .wav")
    path.parent.mkdir(parents=True, exist_ok=True)
    argv = _recorder_argv(status["binary"], path, device)
    return subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def stop_recording(proc, timeout=5):
    if proc.poll() is not None:
        return proc.returncode
    proc.terminate()
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        return proc.wait(timeout=timeout)


def transcribe(wav_path, model_path="", language="en", runner=None):
    """Transcribe a wav file with the detected STT backend."""
    wav = Path(wav_path)
    if not wav.is_file():
        raise VoiceError(f"audio file not found: {wav_path}")
    status = stt_status()
    if not status["available"]:
        raise VoiceError(status["detail"])
    run = runner or subprocess.run
    lang = (language or "en")[:12]
    if status["backend"] in ("whisper-cli", "whisper-cpp"):
        if not model_path or not Path(model_path).is_file():
            raise VoiceError(
                "whisper.cpp needs a model file (ggml-*.bin); set "
                "one in Dayo AI Voice settings")
        out_base = str(wav.with_suffix(""))
        argv = [status["binary"], "-m", str(model_path), "-f", str(wav),
                "-l", lang, "-otxt", "-of", out_base, "-nt"]
        proc = run(argv, capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            raise VoiceError(
                f"whisper.cpp failed: {(proc.stderr or proc.stdout or '').strip()[:300]}")
        txt = Path(out_base + ".txt")
        if not txt.is_file():
            raise VoiceError("whisper.cpp produced no transcript file")
        return txt.read_text(errors="replace").strip()
    # Python `whisper` CLI
    argv = [status["binary"], str(wav), "--output_format", "txt",
            "--output_dir", str(wav.parent), "--language", lang,
            "--fp16", "False"]
    if model_path:
        argv += ["--model", str(model_path)]
    proc = run(argv, capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise VoiceError(
            f"whisper failed: {(proc.stderr or proc.stdout or '').strip()[:300]}")
    txt = wav.with_suffix(".txt")
    if not txt.is_file():
        raise VoiceError("whisper produced no transcript file")
    return txt.read_text(errors="replace").strip()


def speak(text, piper_voice="", language="en", runner=None):
    """Speak text with Piper (voice model required) or espeak-ng."""
    text = (text or "").strip()
    if not text:
        raise VoiceError("nothing to speak")
    if len(text) > 2000:
        text = text[:2000]
    run = runner or subprocess.run
    status = tts_status(piper_voice)
    if not status["available"]:
        raise VoiceError(status["detail"])
    if status["backend"] == "piper":
        if not status["model_ready"]:
            raise VoiceError("Piper voice model not configured")
        argv = [status["binary"], "--model", str(piper_voice),
                "--output_file", "/dev/null"]
        # Piper reads text on stdin and writes audio to the output
        # file; /dev/null would silence it, so instead let Piper
        # stream to stdout... Piper has no stdout-audio flag in all
        # builds; use its default playback device via a temp wav
        # played with pw-play/paplay when present.
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".wav",
                                         delete=False) as fh:
            tmp_wav = fh.name
        argv = [status["binary"], "--model", str(piper_voice),
                "--output_file", tmp_wav]
        proc = run(argv, input=text, capture_output=True, text=True,
                   timeout=120)
        if proc.returncode != 0:
            raise VoiceError(
                f"piper failed: {(proc.stderr or '').strip()[:300]}")
        player = _which("pw-play") or _which("paplay")
        if player:
            run([player, tmp_wav], capture_output=True, text=True,
                timeout=120)
        return {"backend": "piper", "detail": f"spoke via Piper "
                                               f"({tmp_wav})"}
    argv = [status["binary"], text]
    proc = run(argv, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise VoiceError(
            f"espeak-ng failed: {(proc.stderr or '').strip()[:300]}")
    return {"backend": "espeak-ng", "detail": "spoke via espeak-ng"}
