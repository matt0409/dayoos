"""Speech-to-text dictation (Phase 23, §6).

Optional, local-first: whisper.cpp (`whisper-cli`) or
Python `whisper` when installed, with a local model. The
microphone is NEVER opened silently: `dictate()` requires
`confirm=True` (the user pressed the mic button / typed
the command), records for a bounded time via an explicit
recorder binary (pw-record → parec → ffmpeg → arecord),
transcribes locally, and deletes the recording unless
the user opted to keep recordings. Transcripts are
returned to the caller and never written to the audit
log. Text insertion into the focused window happens only
when ydotool/wtype/xdotool is present AND insert=True;
otherwise the text is returned for the user to place —
Dayo never claims insertion it did not perform.
"""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import audit, config as _cfg

RECORDERS = ("pw-record", "parec", "ffmpeg", "arecord")
WHISPER_BINARIES = ("whisper-cli", "whisper-cpp", "whisper")


class DictationError(Exception):
    pass


def _run_default(argv, timeout=300):
    proc = subprocess.run(argv, capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def recorder_status():
    found = {name: shutil.which(name) for name in RECORDERS}
    return {"recorders": found,
            "microphone_note": "Dayo never opens the mic "
                               "without your explicit start "
                               "action; recording is "
                               "bounded and indicated"}


def model_candidates(models_dir=None):
    dirs = [Path(models_dir) if models_dir else None,
            _cfg.data_home() / "whisper-models",
            Path.home() / ".local/share/whisper"]
    found = []
    for directory in dirs:
        if directory and directory.is_dir():
            for path in sorted(directory.iterdir()):
                if path.suffix.lower() in (".bin", ".gguf") \
                        and path.is_file():
                    found.append(str(path))
    return found


def engine_status():
    binaries = {name: shutil.which(name)
                for name in WHISPER_BINARIES}
    models = model_candidates()
    return {
        "binaries": binaries,
        "models": models,
        "recorder": recorder_status()["recorders"],
        "available": bool(
            any(binaries.values()) and models),
        "detail": ("speech recognition unavailable — need "
                   "whisper.cpp (`whisper-cli`) plus a local "
                   "model via App Center; nothing is sent "
                   "to any cloud service"
                   if not (any(binaries.values())
                           and models) else
                   "local whisper ready; mic opens only on "
                   "your explicit dictation action"),
    }


def build_transcribe_argv(binary_name, model, audio_path,
                          language="", out_dir=None):
    if binary_name == "whisper-cli" \
            or binary_name == "whisper-cpp":
        argv = [binary_name, "-m", model, "-f",
                str(audio_path), "-otxt"]
        if out_dir:
            argv += ["-of", str(Path(out_dir) / "out")]
        if language:
            argv += ["-l", language]
        return argv
    if binary_name == "whisper":
        argv = [binary_name, str(audio_path),
                "--model", model,
                "--output_format", "txt",
                "--fp16", "False"]
        if out_dir:
            argv += ["--output_dir", str(out_dir)]
        if language:
            argv += ["--language", language]
        else:
            argv += ["--language", "auto"]
        return argv
    raise DictationError(
        f"unknown whisper binary {binary_name!r}")


def transcribe(audio_path, model=None, language="",
               runner=None):
    """Transcribe an existing audio file locally."""
    state = _cfg.load_state()
    stt = state.get("stt") or {}
    binary = None
    binary_name = ""
    for name in WHISPER_BINARIES:
        path = shutil.which(name)
        if path or runner is not None:
            binary, binary_name = path or name, name
            break
    if not binary:
        raise DictationError(
            "no whisper engine installed (whisper-cli / "
            "whisper) — install via App Center")
    model = model or stt.get("model") or ""
    if not model:
        candidates = model_candidates()
        if not candidates:
            raise DictationError(
                "no local whisper model found — download "
                "one via App Center guidance into "
                "~/.local/share/dayoos/accessibility/"
                "whisper-models")
        model = candidates[0]
    run = runner or _run_default
    with tempfile.TemporaryDirectory() as tmp:
        argv = build_transcribe_argv(
            binary_name, model, audio_path, language,
            out_dir=tmp)
        argv[0] = binary
        rc, _o, err = run(argv)
        if rc != 0:
            raise DictationError(
                f"transcription failed: "
                f"{(err or rc)!s}"[:250])
        txt = Path(tmp) / "out.txt"
        if binary_name == "whisper":
            txt = Path(audio_path).with_suffix(".txt")
            # python whisper writes next to input by default
            # unless output_dir honored; check both.
            in_tmp = Path(tmp) / (Path(audio_path).stem
                                  + ".txt")
            if in_tmp.is_file():
                txt = in_tmp
        text = txt.read_text(errors="ignore").strip() \
            if txt.is_file() else ""
    audit.record("stt.transcribe", binary_name,
                 chars=len(text))
    return {"text": text, "engine": binary_name,
            "model": model}


def _recorder_argv(name, wav_path, seconds):
    if name == "pw-record":
        return [name, "--format", "s16", "--rate", "16000",
                "--channels", "1", "--duration",
                str(seconds), str(wav_path)]
    if name == "parec":
        return [name, "--format=s16le", "--rate=16000",
                "--channels=1",
                f"--file-format=wav",
                f"--device=@DEFAULT_SOURCE@",
                str(wav_path)]
    if name == "ffmpeg":
        return [name, "-y", "-f", "pulse", "-i",
                "default", "-t", str(seconds),
                "-ar", "16000", "-ac", "1", str(wav_path)]
    if name == "arecord":
        return [name, "-q", "-d", str(seconds),
                "-f", "S16_LE", "-r", "16000", "-c", "1",
                str(wav_path)]
    raise DictationError(f"unknown recorder {name}")


def dictate(seconds=10, language="", confirm=False,
            insert=False, runner=None, model=None):
    """Record (bounded) → transcribe locally → optionally
    type into the focused window. confirm=True is the
    user's explicit 'start dictation' action."""
    if not confirm:
        raise DictationError(
            "dictation requires your explicit start "
            "action (confirmation) — the microphone is "
            "never opened silently")
    if not (1 <= int(seconds) <= 120):
        raise DictationError(
            "dictation length must be 1-120 seconds")
    state = _cfg.load_state()
    keep = bool((state.get("stt") or {}).get(
        "keep_recordings"))
    recorder = None
    for name in RECORDERS:
        if shutil.which(name) or runner is not None:
            recorder = name
            break
    if not recorder:
        raise DictationError(
            "no audio recorder found (pw-record/parec/"
            "ffmpeg/arecord) — install PipeWire/PulseAudio "
            "tools via App Center")
    run = runner or _run_default
    tmp_wav = _cfg.data_home() / "dictation.wav"
    tmp_wav.parent.mkdir(parents=True, exist_ok=True)
    audit.record("stt.dictation_start", recorder,
                 seconds=int(seconds))
    argv = _recorder_argv(recorder, tmp_wav, int(seconds))
    rc, _o, err = run(argv, timeout=int(seconds) + 30)
    if rc != 0:
        raise DictationError(
            f"recording failed: {(err or rc)!s}"[:250])
    try:
        result = transcribe(tmp_wav, model=model,
                            language=language, runner=run)
    finally:
        if not keep and tmp_wav.is_file():
            tmp_wav.unlink()
    inserted = False
    insert_detail = "text returned only (no insertion " \
                    "tool present or insertion not asked)"
    if insert:
        from . import osk as _osk
        text = result["text"]
        plan = _osk.plan_type_text(text, runner=run)
        if plan.get("executed"):
            inserted = True
            insert_detail = f"typed via {plan['method']}"
        else:
            insert_detail = plan.get(
                "detail", insert_detail)
    audit.record("stt.dictation_done", recorder,
                 chars=len(result["text"]),
                 inserted=inserted, kept_recording=keep)
    return {**result, "inserted": inserted,
            "insert_detail": insert_detail,
            "recording_deleted": not keep,
            "detail": "recorded locally, transcribed "
                      "locally" + ("; recording deleted"
                                   if not keep else
                                   "; recording kept by "
                                   "your setting")}
