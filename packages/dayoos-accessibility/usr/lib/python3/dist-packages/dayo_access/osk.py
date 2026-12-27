"""On-screen keyboard backend (Phase 23, §9).

The `dayo-osk` GUI renders layouts from this module and
sends keys through the first available real injector:
ydotool (Wayland, needs ydotoold), wtype (Wayland),
xdotool (X11), else clipboard copy (wl-copy/xclip/xsel)
as an explicit fallback that is labelled as such.
Predictive text: NOT IMPLEMENTED (deliberately — an OSK
cannot reliably know whether a password field has focus,
so Dayo never learns what you type beyond the keypress
you made). Login-screen use depends on the display
manager's virtual-keyboard support (SDDM theme) and is
NOT SUPPORTED by Dayo in v1 — documented honestly.
"""

import json
import shutil
import subprocess
from pathlib import Path

SPECIAL_KEYS = {
    "Return": {"label": "Enter", "accessible": "Enter key",
               "wtype": "Return", "xdotool": "Return",
               "ydotool": "28"},
    "BackSpace": {"label": "⌫",
                  "accessible": "Backspace key",
                  "wtype": "BackSpace",
                  "xdotool": "BackSpace", "ydotool": "14"},
    "Tab": {"label": "Tab", "accessible": "Tab key",
            "wtype": "Tab", "xdotool": "Tab",
            "ydotool": "15"},
    "Escape": {"label": "Esc",
               "accessible": "Escape key",
               "wtype": "Escape", "xdotool": "Escape",
               "ydotool": "1"},
    "space": {"label": "Space",
              "accessible": "Space bar",
              "wtype": "space", "xdotool": "space",
              "ydotool": "57"},
}

LAYERS = ("abc", "ABC", "123")


def default_layout():
    rows = [
        list("1234567890"),
        list("qwertyuiop"),
        list("asdfghjkl"),
        list("zxcvbnm"),
    ]
    return {"name": "en",
            "rows": [[{"id": ch, "label": ch, "text": ch}
                      for ch in row] for row in rows],
            "bottom": [
                {"id": "Return", "action": "Return",
                 "weight": 2},
                {"id": "space", "action": "space",
                 "weight": 5},
                {"id": "BackSpace", "action": "BackSpace",
                 "weight": 2}]}


def bundled_layouts_dir(share_root=None):
    if share_root:
        return Path(share_root)
    for candidate in (Path("/usr/share/dayoos-accessibility/layouts"),
                      Path(__file__).resolve().parents[2]
                      / "share" / "dayoos-accessibility"
                      / "layouts"):
        if candidate.is_dir():
            return candidate
    return Path("/usr/share/dayoos-accessibility/layouts")


def load_layout(name, share_root=None):
    """Load+validate a layout JSON. Unknown names fall
    back to the built-in en layout (reported)."""
    if name and all(c.isalnum() or c in "-_" for c in name):
        path = bundled_layouts_dir(share_root) / f"{name}.json"
        if path.is_file():
            try:
                data = json.loads(path.read_text())
                rows = data.get("rows")
                if isinstance(rows, list) and rows and all(
                        isinstance(r, list) and r for r in rows):
                    return {"layout": data,
                            "source": str(path)}
            except (OSError, ValueError):
                pass
    return {"layout": default_layout(),
            "source": "built-in-en",
            "note": f"layout {name!r} not found — using "
                    f"built-in English layout"}


def tools_status():
    return {
        "ydotool": shutil.which("ydotool"),
        "wtype": shutil.which("wtype"),
        "xdotool": shutil.which("xdotool"),
        "wl-copy": shutil.which("wl-copy"),
        "xclip": shutil.which("xclip"),
        "xsel": shutil.which("xsel"),
    }


def _run_default(argv, stdin=None, timeout=20):
    proc = subprocess.run(argv, input=stdin,
                          capture_output=True, text=True,
                          timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def plan_key(action, text=None, tools=None):
    """Return {method, argv|clipboard} for one keypress.
    `action` is a SPECIAL_KEYS id or a literal character."""
    tools = tools if tools is not None else tools_status()
    if action in SPECIAL_KEYS:
        spec = SPECIAL_KEYS[action]
        if tools.get("ydotool"):
            return {"method": "ydotool",
                    "argv": [tools["ydotool"], "key",
                             spec["ydotool"]]}
        if tools.get("wtype"):
            return {"method": "wtype",
                    "argv": [tools["wtype"], "-k",
                             spec["wtype"]]}
        if tools.get("xdotool"):
            return {"method": "xdotool",
                    "argv": [tools["xdotool"], "key",
                             spec["xdotool"]]}
        return {"method": "none", "argv": None,
                "detail": f"special key {action} needs "
                          f"ydotool/wtype/xdotool "
                          f"(none found)"}
    char = text if text is not None else str(action)
    if tools.get("ydotool"):
        return {"method": "ydotool",
                "argv": [tools["ydotool"], "type", "--",
                         char]}
    if tools.get("wtype"):
        return {"method": "wtype",
                "argv": [tools["wtype"], char]}
    if tools.get("xdotool"):
        return {"method": "xdotool",
                "argv": [tools["xdotool"], "type", "--",
                         char]}
    return {"method": "none", "argv": None,
            "detail": "no key injector found "
                      "(ydotool/wtype/xdotool)"}


def plan_type_text(text, tools=None, runner=None):
    """Type arbitrary text (dictation insertion). Uses the
    first available injector; clipboard copy is the last
    resort and is labelled as copy, not typing."""
    explicit = tools is not None
    tools = tools if explicit else tools_status()
    run = runner or _run_default
    for method, binary in (("ydotool", tools.get("ydotool")),
                           ("wtype", tools.get("wtype")),
                           ("xdotool",
                            tools.get("xdotool"))):
        if not binary and (explicit or runner is None):
            continue
        binary = binary or method
        argv = [binary, "type", "--", text] \
            if method in ("ydotool", "xdotool") \
            else [binary, text]
        try:
            rc, _o, err = run(argv)
        except Exception as exc:  # noqa: BLE001
            return {"executed": False, "method": method,
                    "detail": f"{method} failed: {exc}"}
        if rc == 0:
            return {"executed": True, "method": method,
                    "detail": f"typed via {method}"}
        return {"executed": False, "method": method,
                "detail": f"{method} failed: "
                          f"{(err or rc)!s}"[:200]}
    # Clipboard fallback (labelled honestly).
    for method, binary in (("wl-copy",
                            tools.get("wl-copy")),
                           ("xclip", tools.get("xclip")),
                           ("xsel", tools.get("xsel"))):
        if not binary and (explicit or runner is None):
            continue
        binary = binary or method
        argv = [binary] if method == "wl-copy" else \
            [binary, "-selection", "clipboard"] \
            if method == "xclip" else \
            [binary, "--clipboard", "--input"]
        try:
            rc, _o, err = run(argv, stdin=text) \
                if _accepts_stdin(run, method) else \
                (run(argv)[0], "", "")
        except TypeError:
            rc, _o, err = run(argv)
        except Exception as exc:  # noqa: BLE001
            continue
        if rc == 0:
            return {"executed": False, "method": method,
                    "detail": "no key injector; text "
                              "copied to clipboard — "
                              "paste it yourself (Ctrl+V)"}
    return {"executed": False, "method": "none",
            "detail": "no injector or clipboard tool "
                      "found (install ydotool/wtype)"}


def _accepts_stdin(run, _method):
    import inspect
    try:
        return "stdin" in inspect.signature(run).parameters
    except (TypeError, ValueError):
        return False
