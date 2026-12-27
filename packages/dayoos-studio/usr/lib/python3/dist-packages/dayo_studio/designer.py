"""Visual UI designer model + PyQt6 code generation (§3).

Design format (documented, versioned) — `design.json`
at the project root:

    {"format": "dayo-design", "version": 1,
     "window": {"title": str, "width": int,
                "height": int},
     "components": [{"id": str, "type": str,
                     "x": int, "y": int,
                     "width": int, "height": int,
                     "parent": str|null,
                     "properties": {...}}]}

Codegen emits `src/ui_<window>.py`: a Ui class whose
setupUi() builds real PyQt6 widgets at the designer
geometry. Manual-edit protection: a checksum sidecar
records what Studio generated; regeneration refuses
to overwrite a file whose hash drifted (unless forced,
and then a .bak is kept first), and always preserves
the marked USER region verbatim. `src/main.py` (the
user's entry point) is never touched by the designer.
"""

import hashlib
import json
import re
import time
from pathlib import Path

from . import audit
from .config import DESIGN_FORMAT_VERSION

DESIGN_FILE = "design.json"
SIDECAR_FILE = ".dayo-generated.json"
USER_OPEN = "# >>> USER: connections (regeneration preserves this block)"
USER_CLOSE = "# <<< USER: connections"

COMPONENT_TYPES = {
    "label": {"properties": {"text": "str"},
              "default_size": (120, 24)},
    "button": {"properties": {"text": "str",
                               "enabled": "bool"},
               "default_size": (110, 32)},
    "lineedit": {"properties": {"placeholder": "str",
                                 "text": "str"},
                 "default_size": (160, 28)},
    "textedit": {"properties": {"placeholder": "str"},
                 "default_size": (220, 90)},
    "checkbox": {"properties": {"text": "str",
                                 "checked": "bool"},
                 "default_size": (140, 24)},
    "combobox": {"properties": {"items": "list[str]"},
                 "default_size": (160, 28)},
    "list": {"properties": {"items": "list[str]"},
             "default_size": (200, 110)},
    "image": {"properties": {"source": "str"},
              "default_size": (160, 120)},
    "panel": {"properties": {}, "default_size": (240, 160)},
    "progressbar": {"properties": {"value": "int",
                                    "min": "int",
                                    "max": "int"},
                    "default_size": (180, 20)},
    "spinbox": {"properties": {"min": "int",
                                "max": "int",
                                "value": "int"},
                "default_size": (110, 28)},
}

_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class DesignError(Exception):
    pass


class ManualEditConflict(DesignError):
    pass


def slugify(text):
    slug = re.sub(r"[^A-Za-z0-9_]+", "_",
                  str(text or "")).strip("_").lower()
    return slug or "window"


def window_class(title):
    parts = [p for p in re.split(
        r"[^A-Za-z0-9]+", str(title or "")) if p]
    name = "".join(p[:1].upper() + p[1:]
                   for p in parts) or "Window"
    if name[0].isdigit():
        name = "Window" + name
    return name


def new_design(title="Untitled", width=720, height=480):
    return {
        "format": "dayo-design",
        "version": DESIGN_FORMAT_VERSION,
        "window": {"title": str(title),
                   "width": int(width),
                   "height": int(height)},
        "components": [],
    }


def design_path(project_dir):
    return Path(project_dir) / DESIGN_FILE


def load_design(project_dir):
    path = design_path(project_dir)
    if not path.is_file():
        return new_design()
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise DesignError(
            f"design.json unreadable: {exc}") from exc
    return validate_design(data)


def save_design(project_dir, design):
    design = validate_design(design)
    path = design_path(project_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(design, indent=2) + "\n")
    audit.record("design.save", str(path),
                 components=len(design["components"]))
    return {"saved": str(path),
            "components": len(design["components"])}


def validate_design(design):
    if not isinstance(design, dict):
        raise DesignError("design must be a JSON object")
    if design.get("format") != "dayo-design":
        raise DesignError(
            "design.format must be 'dayo-design'")
    if design.get("version") != DESIGN_FORMAT_VERSION:
        raise DesignError(
            f"unsupported design version "
            f"{design.get('version')!r} (expected "
            f"{DESIGN_FORMAT_VERSION})")
    window = design.get("window") or {}
    for key in ("width", "height"):
        value = window.get(key)
        if not isinstance(value, int) or value <= 0:
            raise DesignError(
                f"window.{key} must be a positive int")
    components = design.get("components")
    if not isinstance(components, list):
        raise DesignError("components must be a list")
    seen = set()
    for comp in components:
        cid = comp.get("id")
        if not cid or not _ID_RE.match(str(cid)):
            raise DesignError(
                f"invalid component id {cid!r}")
        if cid in seen:
            raise DesignError(
                f"duplicate component id {cid}")
        seen.add(cid)
        ctype = comp.get("type")
        if ctype not in COMPONENT_TYPES:
            raise DesignError(
                f"unknown component type {ctype!r} "
                f"for {cid} (choose: "
                f"{', '.join(sorted(COMPONENT_TYPES))})")
        for key in ("x", "y", "width", "height"):
            if not isinstance(comp.get(key), int):
                raise DesignError(
                    f"{cid}.{key} must be an int")
        if comp["width"] <= 0 or comp["height"] <= 0:
            raise DesignError(
                f"{cid} size must be positive")
    for comp in components:
        parent = comp.get("parent")
        if parent is not None:
            if parent not in seen:
                raise DesignError(
                    f"{comp['id']} parent {parent!r} "
                    f"does not exist")
            if parent == comp["id"]:
                raise DesignError(
                    f"{comp['id']} cannot parent itself")
    # cycle check along parent chains
    by_id = {c["id"]: c for c in components}
    for comp in components:
        chain, node = set(), comp
        while node is not None:
            if node["id"] in chain:
                raise DesignError(
                    f"parent cycle involving "
                    f"{comp['id']}")
            chain.add(node["id"])
            parent = node.get("parent")
            node = by_id.get(parent) if parent else None
    return design


def add_component(design, ctype, cid=None, x=16, y=16,
                  width=None, height=None, parent=None,
                  properties=None):
    if ctype not in COMPONENT_TYPES:
        raise DesignError(
            f"unknown component type {ctype!r}")
    design = validate_design(json.loads(
        json.dumps(design)))
    existing = {c["id"] for c in design["components"]}
    if cid is None:
        base = ctype
        cid, n = base, 0
        while cid in existing:
            n += 1
            cid = f"{base}{n}"
    if not _ID_RE.match(str(cid)):
        raise DesignError(f"invalid component id {cid!r}")
    if cid in existing:
        raise DesignError(f"duplicate id {cid}")
    dw, dh = COMPONENT_TYPES[ctype]["default_size"]
    comp = {
        "id": cid, "type": ctype, "x": int(x),
        "y": int(y),
        "width": int(width or dw),
        "height": int(height or dh),
        "parent": parent,
        "properties": dict(properties or {}),
    }
    design["components"].append(comp)
    return validate_design(design), comp


def update_component(design, cid, **changes):
    design = validate_design(json.loads(
        json.dumps(design)))
    for comp in design["components"]:
        if comp["id"] == cid:
            allowed = {"x", "y", "width", "height",
                       "parent", "properties", "type"}
            for key, value in changes.items():
                if key not in allowed:
                    raise DesignError(
                        f"unsupported change {key!r}")
                if key == "properties":
                    comp["properties"].update(value)
                else:
                    comp[key] = value
            break
    else:
        raise DesignError(f"no component {cid!r}")
    return validate_design(design)


def remove_component(design, cid):
    design = validate_design(json.loads(
        json.dumps(design)))
    target = next((c for c in design["components"]
                   if c["id"] == cid), None)
    if target is None:
        raise DesignError(f"no component {cid!r}")
    new_parent = target.get("parent")
    kept = []
    for comp in design["components"]:
        if comp["id"] == cid:
            continue
        if comp.get("parent") == cid:
            comp = {**comp, "parent": new_parent}
        kept.append(comp)
    design["components"] = kept
    return validate_design(design)


def hierarchy(design):
    """Nested component tree for the explorer panel."""
    by_parent = {}
    for comp in design.get("components", []):
        by_parent.setdefault(comp.get("parent"),
                             []).append(comp)

    def build(parent):
        return [{"id": c["id"], "type": c["type"],
                 "children": build(c["id"])}
                for c in by_parent.get(parent, [])]

    return build(None)


# ------------------------------------------------------------------ #
# Code generation
# ------------------------------------------------------------------ #

_WIDGET_CLASS = {
    "label": "QLabel", "button": "QPushButton",
    "lineedit": "QLineEdit", "textedit": "QTextEdit",
    "checkbox": "QCheckBox", "combobox": "QComboBox",
    "list": "QListWidget", "image": "QLabel",
    "panel": "QWidget", "progressbar": "QProgressBar",
    "spinbox": "QSpinBox",
}


def _literal(value):
    return repr(value)


def _prop_lines(comp, var):
    props = comp.get("properties") or {}
    ctype = comp["type"]
    lines = []
    if ctype == "label":
        if "text" in props:
            lines.append(
                f"{var}.setText({_literal(props['text'])})")
    elif ctype == "button":
        if "text" in props:
            lines.append(
                f"{var}.setText({_literal(props['text'])})")
        if props.get("enabled") is False:
            lines.append(f"{var}.setEnabled(False)")
    elif ctype == "lineedit":
        if "placeholder" in props:
            lines.append(
                f"{var}.setPlaceholderText("
                f"{_literal(props['placeholder'])})")
        if "text" in props:
            lines.append(
                f"{var}.setText({_literal(props['text'])})")
    elif ctype == "textedit":
        if "placeholder" in props:
            lines.append(
                f"{var}.setPlaceholderText("
                f"{_literal(props['placeholder'])})")
    elif ctype == "checkbox":
        if "text" in props:
            lines.append(
                f"{var}.setText({_literal(props['text'])})")
        if props.get("checked"):
            lines.append(f"{var}.setChecked(True)")
    elif ctype == "combobox":
        items = props.get("items") or []
        if items:
            lines.append(
                f"{var}.addItems({_literal(list(items))})")
    elif ctype == "list":
        items = props.get("items") or []
        if items:
            lines.append(
                f"{var}.addItems({_literal(list(items))})")
    elif ctype == "image":
        source = props.get("source", "")
        lines.append(
            f"{var}.setText({_literal('[image: ' + str(source) + ']')})"
            if source else
            f"{var}.setText('[image]')")
        lines.append(
            f"{var}.setAlignment(Qt.AlignmentFlag.AlignCenter)"
            if False else
            f"# image source {source!r} is a designer "
            f"placeholder; load it in the USER block")
    elif ctype == "progressbar":
        lines.append(
            f"{var}.setRange({int(props.get('min', 0))},"
            f" {int(props.get('max', 100))})")
        lines.append(
            f"{var}.setValue({int(props.get('value', 0))})")
    elif ctype == "spinbox":
        lines.append(
            f"{var}.setRange({int(props.get('min', 0))},"
            f" {int(props.get('max', 99))})")
        lines.append(
            f"{var}.setValue({int(props.get('value', 0))})")
    return lines


def extract_user_block(source):
    if not source:
        return None
    start = source.find(USER_OPEN)
    end = source.find(USER_CLOSE)
    if start < 0 or end < 0 or end <= start:
        return None
    inner_start = source.index("\n", start) + 1
    return source[inner_start:end]


def generate_ui(design, user_block=None):
    design = validate_design(design)
    window = design["window"]
    cls = "Ui" + window_class(window.get("title"))
    by_parent = {}
    for comp in design["components"]:
        by_parent.setdefault(comp.get("parent"),
                             []).append(comp)
    lines = [
        '"""Generated by Dayo Development Studio (Phase 28).',
        "",
        "Do not edit widget construction here by hand:",
        "regenerate from design.json instead. Your own",
        "signal connections belong in the USER block",
        "below (preserved across regenerations), and",
        "application logic belongs in src/main.py.",
        '"""',
        "",
        "from PyQt6.QtWidgets import (",
    ]
    needed = sorted({_WIDGET_CLASS[c["type"]]
                     for c in design["components"]})
    for name in needed:
        lines.append(f"    {name},")
    lines.append(")")
    lines.append("")
    lines.append("")
    lines.append(f"class {cls}:")
    lines.append("    def setupUi(self, window):")
    lines.append(
        f"        window.setWindowTitle("
        f"{_literal(window.get('title', ''))})")
    lines.append(
        f"        window.resize({int(window['width'])}, "
        f"{int(window['height'])})")

    def emit(parent_var, parent_id, depth):
        # All creation lines live in setupUi's body at one
        # indent level; parenting is expressed through the
        # widget constructor argument, not indentation.
        indent = "        " 
        for comp in by_parent.get(parent_id, []):
            var = f"self.{comp['id']}"
            wcls = _WIDGET_CLASS[comp["type"]]
            lines.append(
                f"{indent}{var} = {wcls}({parent_var})")
            lines.append(
                f"{indent}{var}.setObjectName("
                f"{_literal(comp['id'])})")
            lines.append(
                f"{indent}{var}.setGeometry("
                f"{comp['x']}, {comp['y']}, "
                f"{comp['width']}, {comp['height']})")
            for prop_line in _prop_lines(comp, var):
                lines.append(f"{indent}{prop_line}")
            if comp["type"] == "panel":
                emit(var, comp["id"], depth + 1)

    emit("window", None, 0)
    lines.append(f"        {USER_OPEN}")
    if user_block:
        for block_line in user_block.rstrip("\n").splitlines():
            if not block_line.strip():
                lines.append("")
                continue
            # extracted lines already carry setupUi indent;
            # normalize to exactly one level (8 spaces)
            core = block_line[8:] \
                if block_line.startswith(" " * 8) \
                else block_line.lstrip()
            lines.append("        " + core)
    else:
        lines.append(
            "        # e.g. self.button.clicked.connect("
            "self.on_button_clicked)")
    lines.append(f"        {USER_CLOSE}")
    lines.append("")
    lines.append("    def retranslateUi(self, window):")
    lines.append("        pass  # hook for Localization")
    lines.append("")
    return "\n".join(lines)


def _sha256(text):
    return hashlib.sha256(
        text.encode()).hexdigest()


def generated_target(project_dir, design):
    title = (design.get("window") or {}).get("title", "")
    name = f"ui_{slugify(title)}.py"
    return Path(project_dir) / "src" / name, name


def generate_to_project(project_dir, design=None,
                        force=False, user_block=None):
    root = Path(project_dir)
    if not (root / "src").is_dir():
        raise DesignError(
            f"{root} has no src/ — create the design in "
            f"a Dayo project (dayo.json + src/)")
    design = design if design is not None \
        else load_design(root)
    target, name = generated_target(root, design)
    sidecar = root / "src" / SIDECAR_FILE
    existing = target.read_text(errors="replace") \
        if target.is_file() else ""
    recorded = None
    if sidecar.is_file():
        try:
            data = json.loads(sidecar.read_text())
            recorded = (data or {}).get("files", {}) \
                .get(name, {}).get("sha256")
        except (OSError, ValueError):
            recorded = None
    backup = None
    if existing:
        drifted = recorded is None or \
            _sha256(existing) != recorded
        if drifted and not force:
            raise ManualEditConflict(
                f"{name} was edited by hand since "
                f"Studio generated it (checksum "
                f"mismatch). Move your changes into "
                f"the USER block or src/main.py, or "
                f"regenerate with force (a .bak of "
                f"the current file is kept).")
        if drifted and force:
            backup = target.with_suffix(".py.bak")
            backup.write_text(existing)
    if user_block is None:
        user_block = extract_user_block(existing)
    source = generate_ui(design, user_block=user_block)
    target.write_text(source)
    files = {}
    if sidecar.is_file():
        try:
            files = json.loads(sidecar.read_text()) \
                .get("files", {}) or {}
        except (OSError, ValueError):
            files = {}
    files[name] = {
        "sha256": _sha256(source),
        "generated_at": time.strftime(
            "%Y-%m-%dT%H:%M:%S%z", time.gmtime()),
        "design_version": design.get("version"),
    }
    sidecar.write_text(json.dumps(
        {"files": files}, indent=2) + "\n")
    audit.record("design.generate", name,
                 preserved_user_block=bool(user_block),
                 backup=str(backup) if backup else None)
    return {"written": str(target),
            "file": name,
            "preserved_user_block": bool(user_block),
            "backup": str(backup) if backup else None,
            "checksum": files[name]["sha256"]}
