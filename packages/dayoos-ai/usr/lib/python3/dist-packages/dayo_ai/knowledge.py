"""Built-in Dayo OS guide: offline answers to OS questions.

Matches common how-to questions against real Dayo components and
documentation. Storage/update/network answers are computed live
from the Phase 9 (devices) and Phase 11 (updates) engines — never
fabricated. When nothing matches, returns None and the assistant
falls back to a configured AI provider (or explains honestly that
no provider is available).
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, "/usr/lib/python3/dist-packages")


def _devices():
    from dayo_devices import engine as dev  # noqa: PLC0415
    return dev


def _updates():
    from dayo_updates import engine as upd  # noqa: PLC0415
    return upd


def _filesystem_rows():
    """Real per-filesystem usage (statvfs on actual mounts)."""
    import os
    mounts = []
    try:
        for dev in _devices().storage_devices():
            for mount in dev.get("mounted") or []:
                if mount not in mounts:
                    mounts.append(mount)
    except Exception:  # noqa: BLE001 - fall through to /proc/mounts
        pass
    if not mounts:
        try:
            for line in Path("/proc/mounts").read_text().splitlines():
                parts = line.split()
                if len(parts) >= 2 and (parts[0].startswith("/dev")
                                        or parts[0] == "overlay"):
                    if parts[1] not in mounts:
                        mounts.append(parts[1])
        except Exception:  # noqa: BLE001
            pass
    if "/" not in mounts:
        mounts.append("/")
    rows = []
    for mount in mounts:
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        if total <= 0:
            continue
        used = total - free
        rows.append({
            "mountpoint": mount,
            "size_gb": round(total / 1e9, 1),
            "used_gb": round(used / 1e9, 1),
            "free_gb": round(free / 1e9, 1),
            "use_percent": round(used * 100 / total),
        })
    return rows


def _live_storage():
    try:
        rows = _filesystem_rows()
    except Exception:  # noqa: BLE001
        rows = []
    if not rows:
        return ("I couldn't read storage information just now. "
                "Open **Device Manager** or run `df -h` in a "
                "terminal for live figures.")
    lines = ["Here's your real storage usage:", ""]
    for row in rows:
        lines.append(f"- `{row['mountpoint']}` — {row['used_gb']} GB "
                     f"of {row['size_gb']} GB used "
                     f"({row['use_percent']}%, {row['free_gb']} GB free)")
    lines.append("")
    lines.append("For device detail, open **Dayo Device Manager**.")
    return "\n".join(lines)


def _live_updates():
    try:
        result = _updates().check_updates()
    except Exception:  # noqa: BLE001
        return ("I couldn't check for updates just now. Open the "
                "**Dayo Update Center** to check manually.")
    pending = result.get("pending") or result.get("updates") or []
    security = [u for u in pending
                if isinstance(u, dict) and
                u.get("security") is True] if pending else []
    if isinstance(pending, list) and pending:
        text = (f"There are **{len(pending)}** update(s) available"
                + (f", including **{len(security)}** security "
                   f"update(s)" if security else "") + ".")
        text += ("\n\nOpen the **Dayo Update Center** to review "
                 "and install them — nothing installs automatically "
                 "except opt-in security updates.")
        return text
    return ("You're up to date — the Update Center reports no "
            "pending updates right now. (Checks run against the "
            "real package archives; open Update Center any time "
            "to re-check.)")


def _live_network():
    try:
        ifaces = _devices().network_interfaces()
    except Exception:  # noqa: BLE001
        return ("NetworkManager data is unavailable right now. "
                "Use the tray network icon or `nmcli device status`.")
    lines = ["Current network interfaces (Device Manager):", ""]
    for iface in ifaces:
        lines.append(f"- `{iface.get('name', '?')}` — "
                     f"{iface.get('type') or 'unknown type'}, "
                     f"state: {iface.get('state') or 'unknown'}"
                     + (f", IPv4 {iface['ipv4']}"
                        if iface.get("ipv4") else ""))
    return "\n".join(lines)


def _live_voice():
    try:
        from . import voice  # noqa: PLC0415
        status = voice.voice_status()
        stt, tts, rec = status["stt"], status["tts"], status["recorder"]
        return ("Voice in Dayo AI is **push-to-talk only** "
                "(nothing records continuously):\n\n"
                f"- Speech-to-text: {stt['detail']}\n"
                f"- Text-to-speech: {tts['detail']}\n"
                f"- Recording: {rec['detail']}\n"
                f"- Wake word: not supported "
                f"({status['wake_word']['reason']})")
    except Exception:  # noqa: BLE001
        return ("Voice features need whisper.cpp/Piper or "
                "espeak-ng installed; see Dayo AI Settings → Voice "
                "and docs/VOICE-ASSISTANT.md.")


def _live_ai_models():
    try:
        from . import models  # noqa: PLC0415
        hw = models.hardware_summary()
        ram = hw.get("total_ram_gb")
        recs = [r for r in models.recommend(hw)
                if r["verdict"] in ("comfortable", "workable")]
        ollama = models.ollama_status()
        lines = ["Local AI on Dayo OS runs through **Ollama** "
                 "(or llama.cpp/GGUF):"]
        lines.append(f"- Ollama: {ollama['detail']}")
        if ram:
            lines.append(f"- This machine: {ram:g} GB RAM detected")
        if recs:
            lines.append("- Models that fit this hardware:")
            for rec in recs[:4]:
                lines.append(f"  - {rec['name']} "
                             f"(~{rec['size_gb']:g} GB download, "
                             f"~{rec['ram_gb']:g} GB RAM)")
        lines.append("")
        lines.append("Open **Dayo AI → Settings → Local models** "
                     "to see requirements before any download. "
                     "Nothing downloads without your confirmation.")
        return "\n".join(lines)
    except Exception:  # noqa: BLE001
        return ("Local models run via Ollama. Open Dayo AI "
                "Settings → Local models for hardware-aware "
                "recommendations.")


# (topic, [regex patterns], answer-or-callable)
_RULES = [
    ("capabilities",
     [r"what can you do", r"can you help", r"help me", r"^\s*help\s*$",
      r"who are you", r"what are you"],
     "I'm **Dayo AI**, the assistant built into Dayo OS. I can:\n\n"
     "- Answer Dayo OS how-to questions from the built-in guide "
     "(this answer came from the guide, not a cloud model)\n"
     "- Report real system info: storage, network, updates\n"
     "- Open Dayo tools for you (App Center, Backup, Security "
     "Center, …) — with your confirmation first\n"
     "- Chat using a local model (Ollama / llama.cpp) or, only if "
     "you enable it, a cloud provider with your own API key\n"
     "- Summarize/explain files you attach (files are read locally "
     "and never modified)\n"
     "- Push-to-talk voice input/output when whisper.cpp/Piper "
     "are installed\n\n"
     "Try: “how do I check storage?”, “how do I update Dayo OS?”, "
     "“open the App Center”, or attach a log file and ask me to "
     "explain it."),

    ("wallpaper",
     [r"wallpaper", r"background image", r"change.*desktop.*image"],
     "To change the wallpaper: open **Settings** (KDE System "
     "Settings) and search for “Wallpaper”, or right-click a free "
     "area of the desktop for the wallpaper option. Dayo OS ships "
     "its branded wallpaper with the ISO; custom images can be "
     "added in the same dialog. I can open Settings for you — ask "
     "me to “open Settings”."),

    ("install_app",
     [r"install.*(app|application|software|program)", r"add.*(app|software)",
      r"uninstall|remove.*(app|application|program)"],
     "Install software with the **Dayo App Center** "
     "(`dayo-app-center`): it searches the real Debian archives "
     "and Flatpak remotes you've enabled, shows version/source, "
     "and asks for confirmation (and administrator authentication) "
     "before changing anything. Terminal equivalent: "
     "`sudo apt install <package>`. Dayo never auto-runs "
     "downloaded .exe/.msi/.apk files — Windows/Android apps go "
     "through the Compatibility Center's user-installed runtimes."),

    ("wifi",
     [r"wi-?fi", r"wireless", r"connect.*(internet|network)"],
     "Connect to Wi-Fi with the network tray icon (KDE Plasma "
     "NetworkManager applet) or in **Settings → Connections**. "
     "Dayo ships broad Wi-Fi firmware (Intel/Realtek/Broadcom/"
     "Atheros/MediaTek) in the ISO. Terminal check: "
     "`nmcli device status`."),
    ("network_status",
     [r"network status", r"am i connected", r"interfaces"],
     _live_network),

    ("storage",
     [r"storage", r"disk space", r"how much.*(space|disk)"],
     _live_storage),

    ("updates",
     [r"update.*(dayo|system|os)", r"(system|os) update",
      r"upgrade", r"check for updates"],
     _live_updates),

    ("audio",
     [r"audio", r"sound", r"microphone.*(not|problem|trouble)",
      r"no sound", r"volume"],
     "Audio troubleshooting on Dayo OS:\n\n"
     "1. Click the speaker tray icon and check the output device "
     "and volume.\n"
     "2. **Settings → Audio** lists input/output devices; pick the "
     "correct defaults.\n"
     "3. Terminal: `pactl info` (PipeWire/PulseAudio server) and "
     "`pactl list short sinks`.\n"
     "4. Still silent? Open **Device Manager** to confirm your "
     "audio hardware is detected, then check the firmware/driver "
     "guidance it shows."),

    ("bluetooth",
     [r"bluetooth"],
     "Pair Bluetooth devices from the Bluetooth tray icon "
     "(KDE Bluedevil) or **Settings → Bluetooth**. Dayo uses the "
     "standard BlueZ stack; make sure the device is discoverable "
     "and click “Add new device”. Terminal equivalent: "
     "`bluetoothctl`."),

    ("backup",
     [r"backup", r"restore", r"recover.*(data|files|system)",
      r"lost.*password", r"forgot.*password"],
     "Backups are handled by **Dayo Backup & Recovery** "
     "(`dayo-backup-manager`, Phase 6): scheduled rsync personal "
     "backups and encrypted Borg system-config backups, with a "
     "recovery boot entry. Restore asks for confirmation with "
     "safety copies and never overwrites silently. Forgotten "
     "password? Boot the live ISO, mount the system, and reset "
     "with `chroot` + `passwd` (see docs/RECOVERY-GUIDE.md). I "
     "can open Backup for you."),

    ("security_help",
     [r"firewall", r"virus|malware scan", r"secure boot",
      r"encrypt"],
     "Security is managed by the **Dayo Security Center** "
     "(`dayo-security-center`, Phase 14): nftables firewall "
     "(inbound-deny by default, rollback-safe), on-demand ClamAV "
     "scanning with confirmation-gated quarantine (no fake "
     "'real-time' claims), and encryption/Secure Boot status. "
     "Leave Secure Boot **enabled** — Dayo boots via Debian's "
     "signed shim. LUKS encryption is offered at install time; "
     "enabling it later requires a verified backup first."),

    ("performance_help",
     [r"slow", r"performance", r"speed up", r"benchmark"],
     "For slowness, open the **Dayo Performance Center** "
     "(`dayo-performance-center`, Phase 13): it shows *measured* "
     "CPU/RAM/GPU/storage/network figures (no invented scores), "
     "protected startup management, power profiles, and "
     "reversible, confirmation-gated optimizations. Dayo AI can "
     "also run a read-only diagnostic — ask for one."),

    ("drivers",
     [r"driver", r"graphics card|gpu.*(driver|problem)", r"hardware.*(support|compat)"],
     "Hardware and drivers: open **Dayo Device Manager** "
     "(`dayo-device-manager`, Phase 9). It inventories real "
     "hardware from sysfs and gives environment-aware driver "
     "guidance (including NVIDIA options when applicable). Dayo "
     "ships broad firmware in the ISO; proprietary drivers are "
     "installed only with your explicit confirmation."),

    ("local_models",
     [r"local (ai|model)", r"run.*(ai|model).*offline",
      r"ollama|llama", r"offline.*(ai|model|assistant)"],
     _live_ai_models),

    ("ai_privacy",
     [r"privacy.*(ai|dayo ai)", r"(ai|dayo ai).*privacy",
      r"does.*(dayo ai|you).* (send|upload|collect)",
      r"api key"],
     "Dayo AI privacy, in short:\n\n"
     "- **Local by default.** Ollama/llama.cpp run on this "
     "machine; nothing leaves it.\n"
     "- **Cloud is opt-in.** OpenAI/Gemini/Anthropic/OpenRouter "
     "work only after you enable them *and* store your own API "
     "key (Secret Service/keyring, or a 0600 file fallback). "
     "Keys are never committed or logged.\n"
     "- **Files:** attachments are read locally; sending them to "
     "a cloud provider requires your explicit per-send consent.\n"
     "- **Voice:** push-to-talk only; no continuous recording; "
     "no wake word in v1.\n"
     "- **Retention:** conversations stay in "
     "`~/.local/share/dayoos-ai/` until you delete them or set "
     "a retention policy in Settings → Privacy.\n\n"
     "Full details: docs/AI-PRIVACY.md and docs/AI-SECURITY.md."),

    ("voice_help",
     [r"voice", r"microphone", r"speak|talk to you|listen"],
     _live_voice),

    ("open_settings",
     [r"open.*settings"],
     "Opening **Settings** for you — that launches KDE System "
     "Settings (`systemsettings`). Use the action button in this "
     "chat, or run `systemsettings`."),

    ("hello",
     [r"^\s*(hi|hello|hey)\b"],
     "Hello! I'm Dayo AI, built into Dayo OS. Ask me how something "
     "works (“how do I update Dayo OS?”), for real system info "
     "(“check storage”), or to open a Dayo tool (“open the App "
     "Center”)."),
]


def answer(question):
    """Return {'topic','text'} for a guide match, else None."""
    q = (question or "").lower()
    for topic, patterns, content in _RULES:
        for pattern in patterns:
            if re.search(pattern, q):
                text = content() if callable(content) else content
                return {"topic": topic, "text": text,
                        "source_kind": "guide"}
    return None


def topics():
    return [topic for topic, _p, _c in _RULES]
