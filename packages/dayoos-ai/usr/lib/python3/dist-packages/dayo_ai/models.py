"""Local model management for Dayo AI (Phase 17).

Curated Ollama catalogue with honest size/RAM requirements,
hardware-aware recommendations (never assumes a machine can run
large models), validated argv construction for `ollama pull/rm`
and llama-server launches, and GGUF discovery. Nothing is ever
downloaded without explicit user confirmation; GPU layer counts
are user settings, never claimed as active acceleration.
"""

import re
import shutil
import subprocess
from pathlib import Path

from . import config as _cfg

# Sizes are the published GGUF/Ollama blob sizes (approx, GB);
# RAM figures assume CPU inference with Q4_K_M-class quantization.
CATALOG = [
    {"id": "llama3.2:1b", "name": "Llama 3.2 1B", "engine": "ollama",
     "size_gb": 1.3, "ram_gb": 2.0, "context": 128000,
     "note": "Fast everyday chat; comfortable on modest hardware."},
    {"id": "qwen2.5:3b", "name": "Qwen 2.5 3B", "engine": "ollama",
     "size_gb": 1.9, "ram_gb": 3.0, "context": 32768,
     "note": "Strong small model, good instruction following."},
    {"id": "llama3.2:3b", "name": "Llama 3.2 3B", "engine": "ollama",
     "size_gb": 2.0, "ram_gb": 3.5, "context": 128000,
     "note": "Balanced quality/speed for 8 GB machines."},
    {"id": "phi3:mini", "name": "Phi-3 Mini (3.8B)", "engine": "ollama",
     "size_gb": 2.3, "ram_gb": 3.5, "context": 128000,
     "note": "Microsoft's compact reasoning-oriented model."},
    {"id": "gemma3:4b", "name": "Gemma 3 4B", "engine": "ollama",
     "size_gb": 3.3, "ram_gb": 5.0, "context": 128000,
     "note": "Google's multimodal 4B (vision-capable in Ollama)."},
    {"id": "mistral:7b", "name": "Mistral 7B", "engine": "ollama",
     "size_gb": 4.1, "ram_gb": 6.0, "context": 32768,
     "note": "Capable general-purpose 7B."},
    {"id": "qwen2.5:7b", "name": "Qwen 2.5 7B", "engine": "ollama",
     "size_gb": 4.7, "ram_gb": 7.0, "context": 32768,
     "note": "Strong 7B for coding and multilingual chat."},
    {"id": "llama3.1:8b", "name": "Llama 3.1 8B", "engine": "ollama",
     "size_gb": 4.9, "ram_gb": 7.0, "context": 128000,
     "note": "Meta's widely-used 8B general model."},
    {"id": "qwen2.5:32b", "name": "Qwen 2.5 32B", "engine": "ollama",
     "size_gb": 19.0, "ram_gb": 24.0, "context": 32768,
     "note": "Needs a powerful machine (24 GB+ RAM)."},
]

_MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/:@]{0,127}$")


def validate_model_id(model_id):
    """Reject anything that could smuggle flags or shell syntax."""
    if not isinstance(model_id, str) or not _MODEL_ID_RE.match(model_id):
        raise ValueError(f"invalid model id: {model_id!r}")
    if model_id.startswith("-"):
        raise ValueError(f"invalid model id: {model_id!r}")
    return model_id


def catalog_entry(model_id):
    for entry in CATALOG:
        if entry["id"] == model_id:
            return dict(entry)
    return None


def default_models_dir():
    return _cfg.data_home() / "models"


def hardware_summary(runner=None):
    """Detected RAM/CPU/GPU facts (no invented VRAM figures)."""
    total_mb = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                total_mb = int(line.split()[1]) // 1024
                break
    except Exception:  # noqa: BLE001
        total_mb = None
    gpus = []
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_devices import engine as dev  # noqa: PLC0415
        info = dev.memory_info()
        if total_mb is None and info.get("total_mb"):
            total_mb = int(info["total_mb"])
        for gpu in dev.gpus():
            gpus.append({"name": gpu.get("name") or "GPU",
                         "renderer": gpu.get("renderer", "")})
    except Exception:  # noqa: BLE001 - devices engine optional here
        pass
    return {
        "total_ram_mb": total_mb,
        "total_ram_gb": round(total_mb / 1024, 1) if total_mb else None,
        "cpu_count": _cpu_count(runner),
        "gpus": gpus,
    }


def _cpu_count(runner=None):
    try:
        import os
        return os.cpu_count() or 0
    except Exception:  # noqa: BLE001
        return 0


def recommend(hardware=None):
    """Catalogue entries annotated for the detected hardware."""
    hw = hardware if hardware is not None else hardware_summary()
    ram_gb = hw.get("total_ram_gb")
    out = []
    for entry in CATALOG:
        item = dict(entry)
        if ram_gb is None:
            item["verdict"] = "unknown"
            item["reason"] = "RAM could not be detected"
        elif ram_gb >= entry["ram_gb"] * 2:
            item["verdict"] = "comfortable"
            item["reason"] = ("fits easily in "
                              f"{ram_gb:g} GB RAM (needs ~"
                              f"{entry['ram_gb']:g} GB)")
        elif ram_gb >= entry["ram_gb"] * 1.15:
            item["verdict"] = "workable"
            item["reason"] = ("tight but usable on "
                              f"{ram_gb:g} GB RAM; expect slower "
                              f"replies")
        else:
            item["verdict"] = "not_enough_ram"
            item["reason"] = (f"needs ~{entry['ram_gb']:g} GB RAM; "
                              f"this machine has {ram_gb:g} GB")
        out.append(item)
    return out


def ollama_status():
    binary = shutil.which("ollama")
    return {
        "available": binary is not None,
        "binary": binary or "",
        "detail": ("Ollama found" if binary else
                   "Ollama is not installed (see docs/LOCAL-MODELS.md)"),
    }


def llama_cpp_status():
    binary = shutil.which("llama-server") or shutil.which("llama-cli")
    return {
        "available": binary is not None,
        "binary": binary or "",
        "detail": ("llama.cpp found" if binary else
                   "llama.cpp (llama-server) is not installed"),
    }


def list_ollama_models(runner=None):
    """Installed Ollama model names (empty if Ollama absent)."""
    if not shutil.which("ollama"):
        raise RuntimeError("Ollama is not installed")
    run = runner or subprocess.run
    proc = run(["ollama", "list"], capture_output=True, text=True,
               timeout=20)
    if proc.returncode != 0:
        raise RuntimeError(f"ollama list failed: {proc.stderr.strip()}")
    names = []
    for line in (proc.stdout or "").splitlines()[1:]:  # skip header
        parts = line.split()
        if parts:
            names.append(parts[0])
    return names


def ollama_pull_argv(model_id):
    return ["ollama", "pull", validate_model_id(model_id)]


def ollama_remove_argv(model_id):
    return ["ollama", "rm", validate_model_id(model_id)]


def list_gguf_models(models_dir=None):
    """GGUF files in the local models directory with sizes."""
    directory = Path(models_dir) if models_dir else default_models_dir()
    out = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.gguf")):
            try:
                size = path.stat().st_size
            except OSError:
                continue
            out.append({"name": path.name, "path": str(path),
                        "size_bytes": size,
                        "size_gb": round(size / 1e9, 2)})
    return out


def llama_server_argv(gguf_path, port=8080, ctx=4096, gpu_layers=0,
                      host="127.0.0.1"):
    """Validated llama-server argv. Loopback-only by design: a
    local model server must not silently listen on the LAN."""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(
            "llama-server is restricted to loopback addresses in "
            "Dayo AI; refusing to bind a non-local interface")
    path = Path(gguf_path)
    if path.suffix != ".gguf" or not path.is_file():
        raise ValueError(f"GGUF model file not found: {gguf_path}")
    if not (1 <= int(port) <= 65535):
        raise ValueError(f"invalid port: {port}")
    if int(ctx) < 512:
        raise ValueError(f"context must be >= 512, got {ctx}")
    if int(gpu_layers) < 0:
        raise ValueError(f"gpu_layers must be >= 0, got {gpu_layers}")
    return ["llama-server", "-m", str(path), "--host", host,
            "--port", str(int(port)), "-c", str(int(ctx)),
            "-ngl", str(int(gpu_layers))]
