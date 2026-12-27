"""Boot recovery inspection for Dayo OS (Phase 19).

Read-only analysis of the installed GRUB configuration:
menu entries classified (normal / recovery / safe-graphics /
diagnostic), default entry, saved-entry state, and whether
the Dayo recovery entries from ``/etc/grub.d/41-dayo-recovery``
are present. Repair *plans* are generated with strict device
validation; execution is pkexec-gated, confirmed, and never
overwrites entries silently (grub-mkconfig regenerates from
grub.d, so the Dayo snippet is the fix, not hand-edited
grub.cfg).
"""

import re
import shutil
from pathlib import Path

from .tasks import _default_runner


class BootError(Exception):
    pass


_MENUENTRY_RE = re.compile(r"menuentry\s+'([^']+)'|menuentry\s+\"([^\"]+)\"")


def parse_menuentries(grub_cfg_text):
    titles = []
    for match in _MENUENTRY_RE.finditer(grub_cfg_text or ""):
        titles.append(match.group(1) or match.group(2) or "")
    return titles


def classify(title):
    low = (title or "").lower()
    if "recovery" in low:
        return "recovery"
    if "safe graphics" in low or "nomodeset" in low:
        return "safe-graphics"
    if "diagnostic" in low or "memtest" in low:
        return "diagnostic"
    return "normal"


def inspect(grub_cfg_path="/boot/grub/grub.cfg",
            grubenv_path="/boot/grub/grubenv"):
    path = Path(grub_cfg_path)
    if not path.is_file():
        return {"available": False,
                "detail": f"GRUB config not found at {path} "
                          f"(live ISO mounts may differ)"}
    try:
        text = path.read_text(errors="ignore")
    except OSError as exc:
        return {"available": False, "detail": str(exc)}
    titles = parse_menuentries(text)
    entries = [{"title": t, "kind": classify(t)} for t in titles]
    kinds = {e["kind"] for e in entries}
    default = None
    m = re.search(r"^set\s+default\s*=\s*\"?([^\s\"\n]+)", text,
                  re.MULTILINE)
    if m:
        default = m.group(1)
    saved = None
    env_path = Path(grubenv_path)
    if env_path.is_file():
        try:
            for line in env_path.read_text(
                    errors="ignore").splitlines():
                if line.startswith("saved_entry="):
                    saved = line.split("=", 1)[1].strip()
        except OSError:
            pass
    return {
        "available": True,
        "path": str(path),
        "entries": entries,
        "count": len(entries),
        "default": default,
        "saved_entry": saved,
        "has_recovery": "recovery" in kinds,
        "has_safe_graphics": "safe-graphics" in kinds,
        "has_diagnostic": "diagnostic" in kinds,
        "detail": (f"{len(entries)} boot entries ({', '.join(sorted(kinds)) or 'none classified'})"
                   if entries else "no menuentries parsed"),
    }


_DISK_RE = re.compile(r"^/dev/(sd[a-z]|nvme\d+n\d+|vd[a-z])$")


def validate_grub_device(device):
    """Whole-disk devices only (never partitions, never host
    assumptions)."""
    if not _DISK_RE.match(device or ""):
        raise BootError(
            f"{device!r} is not a whole-disk device "
            f"(/dev/sdX, /dev/nvmeXnY, /dev/vdX)")
    return device


def repair_plan(device):
    """Bootloader repair plan (no execution). Regenerating
    config picks up /etc/grub.d/41-dayo-recovery entries."""
    validate_grub_device(device)
    for tool in ("grub-install", "update-grub"):
        if not shutil.which(tool) and tool == "update-grub" \
                and not shutil.which("grub-mkconfig"):
            raise BootError(
                "GRUB tools not found on this system")
    steps = [
        ["grub-install", "--target=x86_64-efi",
         "--efi-directory=/boot/efi", "--bootloader-id=DAYOOS",
         device],
        ["grub-mkconfig", "-o", "/boot/grub/grub.cfg"],
    ]
    return {
        "device": device,
        "steps": steps,
        "note": ("Plan only. Executes via pkexec after "
                 "confirmation. update-grub regenerates "
                 "entries from /etc/grub.d (including Dayo's "
                 "recovery snippet) — existing entries are "
                 "regenerated, never hand-overwritten."),
        "warnings": [
            "Back up important data first.",
            "Wrong device brick the boot — double-check the "
            "target disk.",
            "UEFI systems: /boot/efi must be the ESP mount.",
        ],
    }


def execute_repair(device, *, confirm=False, runner=None):
    if not confirm:
        raise BootError("bootloader repair requires confirmation")
    plan = repair_plan(device)
    run = runner or _default_runner
    results = []
    for argv in plan["steps"]:
        rc, out, err = run(["pkexec"] + argv)
        results.append({"argv": argv, "returncode": rc,
                        "output": (out + err)[-1000:]})
        if rc != 0:
            break
    return {"device": device, "results": results,
            "ok": all(r["returncode"] == 0 for r in results)}


def grub_snippet_status(grub_d="/etc/grub.d"):
    snippet = Path(grub_d) / "41-dayo-recovery"
    return {"present": snippet.is_file(),
            "path": str(snippet),
            "executable": snippet.is_file()
            and bool(snippet.stat().st_mode & 0o111),
            "detail": ("Dayo recovery entries snippet installed"
                       if snippet.is_file()
                       else "snippet not installed — recovery/"
                            "safe-graphics entries come from "
                            "the live ISO entries only")}
