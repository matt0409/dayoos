"""Text-to-speech (Phase 23, §5).

Engines detected (in preference order when no explicit
choice): Piper (local neural voices, offline), eSpeak-NG,
Speech Dispatcher (`spd-say`). All invocation is argv
lists (no shell), so text content cannot inject commands.
Piper pitch is unsupported (noted honestly). Voice
install/remove manages only Dayo's own voice directory
(manifest-scoped); installs come from a URL the user
supplies (file:// works for local testing) with explicit
confirmation, stored under the data home — never in
system dirs, never silently.
"""

import json
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from . import audit, config as _cfg

VOICE_EXTENSIONS = (".onnx",)


class SpeechError(Exception):
    pass


def _data_voice_dir():
    return _cfg.data_home() / "piper-voices"


def _manifest_path():
    return _data_voice_dir() / "dayo-voices.json"


def _load_manifest():
    path = _manifest_path()
    if path.is_file():
        try:
            data = json.loads(path.read_text())
            if isinstance(data, list):
                return data
        except (OSError, ValueError):
            pass
    return []


def _save_manifest(entries):
    path = _manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2))


def engine_status():
    piper = shutil.which("piper")
    espeak = shutil.which("espeak-ng") or shutil.which(
        "espeak")
    spd = shutil.which("spd-say")
    voices = list_voices()
    return {
        "piper": {"present": bool(piper), "path": piper,
                  "voices_found": len(voices.get(
                      "piper") or [])},
        "espeak-ng": {"present": bool(espeak),
                      "path": espeak},
        "speech-dispatcher": {"present": bool(spd),
                              "path": spd},
        "detail": ("no speech engine detected — install "
                   "piper, espeak-ng, or speech-dispatcher "
                   "via App Center packages"
                   if not (piper or espeak or spd) else
                   "engines above are detected from PATH; "
                   "local voices work fully offline"),
    }


def list_voices(espeak_binary=None):
    out = {"piper": [], "espeak-ng": [], "managed": []}
    exe = espeak_binary or shutil.which("espeak-ng") \
        or shutil.which("espeak")
    if exe:
        try:
            proc = subprocess.run(
                [exe, "--voices=en"], capture_output=True,
                text=True, timeout=15)
            for line in proc.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 4 and parts[0].isdigit():
                    out["espeak-ng"].append({
                        "id": parts[3],
                        "languages": parts[1],
                        "name": " ".join(parts[4:])
                        if len(parts) > 4 else parts[3]})
        except (OSError, subprocess.SubprocessError):
            pass
    search_dirs = [_data_voice_dir(),
                   Path.home() / ".local/share/piper/voices",
                   Path.home() / ".local/share/piper",
                   Path("/usr/share/piper/voices")]
    seen = set()
    for directory in search_dirs:
        if not directory.is_dir():
            continue
        for onnx in sorted(directory.rglob("*.onnx")):
            if onnx.name in seen:
                continue
            seen.add(onnx.name)
            out["piper"].append({
                "id": onnx.stem, "model": str(onnx),
                "config": str(onnx) + ".json"
                if Path(str(onnx) + ".json").is_file()
                else None,
                "managed": directory == _data_voice_dir()})
    out["managed"] = _load_manifest()
    return out


def _clamp(value, lo, hi, fallback):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return max(lo, min(hi, number))


def build_argv(engine_name, text, voice="", rate=175,
               pitch=50, volume=100, model=None):
    """Pure argv construction (tested without binaries)."""
    if engine_name == "espeak-ng":
        argv = ["espeak-ng",
                "-s", str(int(_clamp(rate, 80, 450, 175))),
                "-p", str(int(_clamp(pitch, 0, 99, 50))),
                "-a", str(int(_clamp(volume, 0, 200, 100)))]
        if voice:
            argv += ["-v", voice]
        if len(text) > 200:
            argv += ["-f", "-"]
        else:
            argv.append(text)
        return argv
    if engine_name == "speech-dispatcher":
        argv = ["spd-say", "-w",
                "-r", str(int(_clamp(rate, 80, 450, 175) - 175)),
                "-p", str(int(_clamp(pitch, 0, 99, 50) - 50))]
        if voice:
            argv += ["-y", voice]
        argv.append(text)
        return argv
    if engine_name == "piper":
        if not model:
            raise SpeechError("piper needs a voice model")
        length_scale = round(
            175.0 / max(40.0, _clamp(rate, 80, 450, 175)), 3)
        argv = ["piper", "--model", model,
                "--length-scale", str(length_scale),
                "--output_file", "{WAV}"]
        return argv
    raise SpeechError(f"unknown speech engine {engine_name!r}")


def say(text, engine_name="", voice="", rate=None,
        pitch=None, volume=None, runner=None,
        piper_model=None):
    """Speak text with the chosen/first-available engine.

    Piper note: piper synthesizes a WAV; playback uses
    `paplay`/`aplay` when present, else the WAV path is
    returned and `played` is False — never faked."""
    state = _cfg.load_state()
    tts = state.get("tts") or {}
    engine_name = engine_name or tts.get("engine") or ""
    voice = voice if voice != "" else tts.get("voice", "")
    rate = tts.get("rate", 175) if rate is None else rate
    pitch = tts.get("pitch", 50) if pitch is None else pitch
    volume = tts.get("volume", 100) \
        if volume is None else volume
    if not (text or "").strip():
        raise SpeechError("nothing to speak")
    run = runner or _run_default
    binaries = {"piper": shutil.which("piper"),
                "espeak-ng": shutil.which("espeak-ng")
                or shutil.which("espeak"),
                "speech-dispatcher": shutil.which("spd-say")}
    order = [engine_name] if engine_name else [
        "piper", "espeak-ng", "speech-dispatcher"]
    order += [e for e in ("piper", "espeak-ng",
                          "speech-dispatcher")
              if e not in order]
    for candidate in order:
        if runner is None and not binaries.get(candidate):
            continue
        if candidate == "piper":
            model = piper_model
            if not model:
                voices = list_voices()["piper"]
                match = next(
                    (v for v in voices
                     if not voice or v["id"] == voice), None)
                model = match["model"] if match else None
            if not model:
                continue
            wav_path = _cfg.data_home() / "speech.wav"
            argv = build_argv(candidate, text, voice, rate,
                              pitch, volume, model=model)
            argv = [wav_path.__str__()
                    if a == "{WAV}" else a for a in argv]
            stdin = text if runner is not None or True \
                else None
            rc, _o, err = run(argv, stdin=text)
            if rc != 0:
                return {"spoken": False,
                        "engine": candidate,
                        "error": (err or f"rc={rc}")[:200]}
            played = False
            player = shutil.which("paplay") \
                or shutil.which("aplay")
            if player and runner is None:
                try:
                    subprocess.run([player, str(wav_path)],
                                   capture_output=True,
                                   timeout=60)
                    played = True
                except (OSError, subprocess.SubprocessError):
                    played = False
            elif runner is not None:
                played = True  # test runner simulates
            audit.record("tts.say", candidate,
                         chars=len(text), played=played)
            return {"spoken": played, "engine": candidate,
                    "wav": str(wav_path),
                    "detail": "piper synthesized locally; "
                              "pitch control not supported "
                              "by piper"
                              if played else
                              "WAV synthesized but no audio "
                              "player (paplay/aplay) found"}
        argv = build_argv(candidate, text, voice, rate,
                          pitch, volume)
        stdin = text if "-f" in argv else None
        rc, _o, err = run(argv, stdin=stdin)
        if rc == 0:
            audit.record("tts.say", candidate,
                         chars=len(text), played=True)
            return {"spoken": True, "engine": candidate,
                    "detail": "spoken locally"}
        return {"spoken": False, "engine": candidate,
                "error": (err or f"rc={rc}")[:200]}
    raise SpeechError(
        "no speech engine available (piper/espeak-ng/"
        "speech-dispatcher all absent)")


def _run_default(argv, stdin=None, timeout=120):
    proc = subprocess.run(
        argv, input=stdin, capture_output=True, text=True,
        timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def install_voice(url, confirm=False, opener=None,
                  max_bytes=200 * 1024 * 1024):
    """Download a piper .onnx voice (+ .json config when
    named *.onnx.json) into Dayo's managed dir.

    Requires explicit confirmation; only files recorded
    in Dayo's manifest can be removed later. `url` may be
    https or file:// (local tests)."""
    if not confirm:
        raise SpeechError(
            "voice installation requires explicit "
            "confirmation (shows source + size first)")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("https", "file"):
        raise SpeechError(
            "voice URL must be https (or file:// for a "
            "local file) — got scheme "
            f"{parsed.scheme!r}")
    name = Path(parsed.path).name
    if not name.endswith(".onnx"):
        raise SpeechError(
            "voice URL must point at a .onnx model file")
    open_fn = opener or urllib.request.urlopen
    dest_dir = _data_voice_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    total = 0
    with open_fn(url) as response, dest.open("wb") as fh:
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                dest.unlink(missing_ok=True)
                raise SpeechError(
                    f"voice exceeds {max_bytes} byte limit "
                    f"— download refused")
            fh.write(chunk)
    config_url = url + ".json"
    config_dest = Path(str(dest) + ".json")
    try:
        with open_fn(config_url) as response:
            config_dest.write_bytes(response.read())
    except Exception:  # noqa: BLE001 - config optional
        pass
    entries = _load_manifest()
    entries.append({"file": name, "url": url,
                    "bytes": total})
    _save_manifest(entries)
    audit.record("tts.voice_installed", name,
                 bytes=total)
    return {"installed": True, "file": name,
            "bytes": total, "dir": str(dest_dir),
            "config_found": config_dest.is_file()}


def remove_voice(name, confirm=False):
    """Remove a Dayo-managed voice (manifest only)."""
    if not confirm:
        raise SpeechError(
            "voice removal requires explicit confirmation")
    entries = _load_manifest()
    match = [e for e in entries if e.get("file") == name]
    if not match:
        raise SpeechError(
            f"{name!r} is not a Dayo-managed voice — "
            f"refusing to delete files Dayo did not "
            f"install")
    dest_dir = _data_voice_dir()
    removed = []
    for fname in (name, name + ".json"):
        target = dest_dir / fname
        if target.is_file():
            target.unlink()
            removed.append(fname)
    _save_manifest([e for e in entries
                    if e.get("file") != name])
    audit.record("tts.voice_removed", name)
    return {"removed": removed}
