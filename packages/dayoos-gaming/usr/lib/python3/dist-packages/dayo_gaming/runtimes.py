"""Gaming runtimes for Dayo OS (Phase 18): detection + guidance.

Steam, Wine, Proton, Lutris, Heroic and Bottles are *detected*
and *guided*, never bundled or silently installed — Steam in
particular is proprietary and Valve-distributed; Dayo OS does
not redistribute it. Wine detection/prefixes are delegated to
the Phase 7 Compatibility Center engine (single source of
truth); installs are delegated to the App Center / apt with
user confirmation.

Proton builds are discovered by scanning the standard Steam
compatibilitytools.d directories (Valve Proton, GE-Proton and
other user-installed builds appear there by name).
"""

import re
import shutil
import subprocess
from pathlib import Path

_PREFIX_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class RuntimeError_(Exception):
    pass


def _which(name):
    return shutil.which(name)


def _home():
    return Path.home()


def steam_roots(extra=()):
    """Candidate Steam root directories (existing ones only)."""
    candidates = list(extra) + [
        _home() / ".local" / "share" / "Steam",
        _home() / ".steam" / "steam",
        _home() / ".steam",
    ]
    out = []
    seen = set()
    for cand in candidates:
        path = Path(cand)
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if (path / "steamapps").is_dir() or \
                (path / "config" / "libraryfolders.vdf").is_file():
            out.append(path)
    return out


def steam_status(extra_roots=()):
    binary = _which("steam")
    roots = [str(p) for p in steam_roots(extra_roots)]
    return {
        "id": "steam",
        "name": "Steam",
        "available": binary is not None,
        "binary": binary or "",
        "roots": roots,
        "detail": (f"Steam found ({binary})" if binary else
                   "Steam is not installed — install it from the "
                   "App Center or Valve (store.steampowered.com); "
                   "Dayo OS does not bundle Steam."),
        "proprietary": True,
    }


def _compat_engine():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_compat import engine as compat  # noqa: PLC0415
    return compat


def wine_status():
    """Delegates to the Phase 7 compatibility engine."""
    try:
        status = _compat_engine().windows_status()
    except Exception as exc:  # noqa: BLE001
        return {"id": "wine", "name": "Wine (Windows games)",
                "available": False, "binary": "", "version": None,
                "prefixes": [],
                "detail": f"Compatibility engine unavailable: {exc}"}
    return {
        "id": "wine",
        "name": "Wine (Windows games)",
        "available": bool(status.get("installed")),
        "binary": (status.get("binaries") or {}).get("wine64")
        or (status.get("binaries") or {}).get("wine") or "",
        "version": status.get("version"),
        "prefixes": status.get("prefixes") or [],
        "storage_bytes": status.get("storage_bytes"),
        "detail": (f"Wine {status.get('version') or ''}".strip()
                   if status.get("installed") else
                   "Wine is not installed — install wine64 from "
                   "the App Center or your distro, then create a "
                   "prefix."),
    }


def list_proton_tools(extra_roots=()):
    """User/Valve-installed Proton builds (compatibilitytools.d)."""
    tools = []
    seen = set()
    for root in steam_roots(extra_roots):
        for base in (root / "compatibilitytools.d",
                     root / "steamapps" / "common"):
            if not base.is_dir():
                continue
            for entry in sorted(base.iterdir()):
                if not entry.is_dir():
                    continue
                name = entry.name
                # Proton builds ship a `proton` script/file.
                has_proton = (entry / "proton").exists() or \
                    name.lower().startswith(("proton", "ge-proton"))
                if not has_proton or name in seen:
                    continue
                seen.add(name)
                files = list(entry.glob("*.vdf"))[:1]
                tools.append({
                    "name": name,
                    "path": str(entry),
                    "kind": ("GE-Proton (custom)"
                             if name.lower().startswith("ge-proton")
                             else "Proton"),
                    "location": str(base),
                    "has_proton_binary": (entry / "proton").exists(),
                })
    return tools


def proton_status(extra_roots=()):
    tools = list_proton_tools(extra_roots)
    steam = steam_status(extra_roots)
    return {
        "id": "proton",
        "name": "Proton (Steam Play)",
        "available": bool(tools),
        "tools": tools,
        "detail": (f"{len(tools)} Proton build(s) found"
                   if tools else
                   ("Steam not detected yet — Proton builds "
                    "appear under Steam's compatibilitytools.d "
                    "once Steam runs." if not steam["roots"]
                    else "No Proton builds found under Steam "
                         "yet.")),
    }


_LAUNCHERS = (
    ("lutris", "lutris", "Lutris",
     _home() / ".config" / "lutris"),
    ("heroic", "heroic", "Heroic Games Launcher",
     _home() / ".config" / "heroic"),
    ("bottles", "bottles", "Bottles",
     _home() / ".local" / "share" / "bottles"),
)


def launcher_statuses():
    out = []
    for pid, binary_name, name, cfg_dir in _LAUNCHERS:
        binary = _which(binary_name)
        out.append({
            "id": pid, "name": name,
            "available": binary is not None,
            "binary": binary or "",
            "config_dir": str(cfg_dir),
            "config_present": cfg_dir.is_dir(),
            "detail": (f"{name} found ({binary})" if binary else
                       f"{name} is not installed — see "
                       f"docs/STEAM-SETUP.md / GAMING-CENTER.md "
                       f"for install guidance."),
        })
    return out


def all_statuses(extra_roots=()):
    return {
        "steam": steam_status(extra_roots),
        "wine": wine_status(),
        "proton": proton_status(extra_roots),
        "launchers": launcher_statuses(),
    }


# ------------------------------------------------------------------ #
# Install guidance (never installs proprietary runtimes itself)

def install_plan(runtime_id):
    """What the user should do to install a runtime.

    Returns App Center delegation info / apt guidance. Dayo
    Gaming never downloads Steam/Proton payloads itself.
    """
    plans = {
        "steam": {
            "id": "steam",
            "method": "app_center",
            "search": "steam",
            "note": "Steam is Valve's proprietary client. Install "
                    "it via your configured software sources "
                    "(App Center lists it when your sources "
                    "provide it) or from "
                    "store.steampowered.com/about. Dayo OS does "
                    "not bundle or redistribute Steam.",
            "manual_url": "https://store.steampowered.com/about/",
        },
        "wine": {
            "id": "wine",
            "method": "apt",
            "argv_hint": ["sudo", "apt", "install", "wine64"],
            "note": "Install wine64 from the Debian archive (or "
                    "WineHQ builds, your choice) via the App "
                    "Center, then create a prefix below. The "
                    "Compatibility Center (Phase 7) remains the "
                    "Wine health authority.",
        },
        "lutris": {
            "id": "lutris", "method": "app_center",
            "search": "lutris",
            "note": "Lutris (open source) via App Center/apt "
                    "when your sources provide it, or lutris.net.",
        },
        "heroic": {
            "id": "heroic", "method": "app_center",
            "search": "heroic",
            "note": "Heroic Games Launcher via App Center/Flatpak "
                    "when your sources provide it, or "
                    "heroicgameslauncher.com.",
        },
        "bottles": {
            "id": "bottles", "method": "app_center",
            "search": "bottles",
            "note": "Bottles via App Center/Flatpak when your "
                    "sources provide it, or usebottles.com.",
        },
        "proton-ge": {
            "id": "proton-ge", "method": "manual",
            "note": "GE-Proton is a community Proton build. "
                    "Download it from its GitHub releases page "
                    "and extract into Steam's "
                    "compatibilitytools.d directory; it then "
                    "appears in Dayo Gaming automatically. Dayo "
                    "OS does not download or bundle it.",
            "manual_url": "https://github.com/GloriousEggroll/"
                          "proton-ge-custom",
        },
    }
    plan = plans.get(runtime_id)
    if plan is None:
        raise RuntimeError_(
            f"unknown runtime {runtime_id!r}; choices: "
            + ", ".join(sorted(plans)))
    return plan


def validate_prefix_name(name):
    if not _PREFIX_NAME_RE.match(name or ""):
        raise RuntimeError_(
            "prefix name must be 1–64 chars of letters, digits, "
            "'.', '_' or '-'")
    return name


def create_prefix_argv(name):
    """Validated `wineboot` argv for a new user prefix.

    Execution is the caller's explicit, confirmed choice; the
    prefix lives in the Phase 7 compat home so both centers
    see the same prefixes.
    """
    validate_prefix_name(name)
    status = wine_status()
    if not status["available"]:
        raise RuntimeError_(status["detail"])
    try:
        home = _compat_engine().compat_home("windows")
    except Exception:  # noqa: BLE001
        home = _home() / ".local" / "share" / "dayoos-compat" / "windows"
    prefix_dir = Path(home) / name
    wine_bin = status["binary"] or "wine64"
    return {
        "argv": [wine_bin, "boot", "--init"],
        "env": {"WINEPREFIX": str(prefix_dir)},
        "prefix_dir": str(prefix_dir),
        "name": name,
        "note": "Creates a fresh Wine prefix (first run "
                "downloads/installs Wine mono/gecko when "
                "available). Long-running; run it when ready.",
    }
