"""Code editor backend services (Phase 28 §5).

The GUI surface is a native text widget; intelligence
lives here over real files: syntax diagnostics via
py_compile, AST outline (classes/functions/imports),
honest formatting (black when present, else a clearly
labelled whitespace tidy — never a fake "formatter"),
and project search (workspace module).
"""

import ast
import py_compile
import shutil
import subprocess
import tempfile
from pathlib import Path


class EditorError(Exception):
    pass


def diagnose_python(source):
    """Compile-check Python source; return problem list."""
    try:
        compile(source, "<editor>", "exec")
        return {"ok": True, "problems": []}
    except SyntaxError as exc:
        return {"ok": False, "problems": [{
            "line": exc.lineno, "column": exc.offset,
            "message": exc.msg,
            "text": (exc.text or "").strip()}]}


def diagnose_file(path):
    p = Path(path)
    if not p.is_file():
        raise EditorError(f"missing file: {path}")
    if p.suffix == ".py":
        result = diagnose_python(
            p.read_text(errors="replace"))
        return {"path": str(p), "kind": "python",
                **result}
    return {"path": str(p), "kind": p.suffix or "text",
            "ok": True, "problems": [],
            "detail": "no checker for this file type"}


def outline_python(source):
    """Classes/functions/imports via AST (no execution)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "error": str(exc),
                "items": []}
    items = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            items.append({"kind": "class",
                          "name": node.name,
                          "line": node.lineno})
        elif isinstance(node, (ast.FunctionDef,
                               ast.AsyncFunctionDef)):
            items.append({"kind": "function",
                          "name": node.name,
                          "line": node.lineno})
        elif isinstance(node, ast.Import):
            for alias in node.names:
                items.append({"kind": "import",
                              "name": alias.name,
                              "line": node.lineno})
        elif isinstance(node, ast.ImportFrom):
            items.append({"kind": "import",
                          "name": node.module or "",
                          "line": node.lineno})
    items.sort(key=lambda i: i["line"])
    return {"ok": True, "items": items}


def tidy_python(source):
    """Whitespace tidy: trailing-space strip + final
    newline. Labelled honestly — this is not black."""
    lines = [line.rstrip()
             for line in str(source).splitlines()]
    return "\n".join(lines) + "\n"


def format_python(source):
    """Format with black when available; else tidy."""
    black = shutil.which("black")
    if not black:
        return {"formatted": tidy_python(source),
                "formatter": "tidy (black not "
                             "installed)",
                "changed": tidy_python(source)
                != source}
    with tempfile.NamedTemporaryFile(
            "w", suffix=".py", delete=False) as fh:
        fh.write(source)
        tmp = fh.name
    try:
        proc = subprocess.run(
            [black, "-q", tmp], capture_output=True,
            text=True, timeout=60)
        if proc.returncode != 0:
            return {"formatted": tidy_python(source),
                    "formatter": "tidy (black failed: "
                    + (proc.stderr or "").strip()[:200]
                    + ")",
                    "changed": tidy_python(source)
                    != source}
        formatted = Path(tmp).read_text()
        return {"formatted": formatted,
                "formatter": "black",
                "changed": formatted != source}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"formatted": tidy_python(source),
                "formatter": f"tidy ({exc})",
                "changed": tidy_python(source)
                != source}
    finally:
        Path(tmp).unlink(missing_ok=True)


def compile_check_tree(project_dir):
    """py_compile every .py under src/ (build-lite)."""
    root = Path(project_dir)
    problems = []
    checked = 0
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        checked += 1
        result = diagnose_python(
            path.read_text(errors="replace"))
        if not result["ok"]:
            problems.append({
                "path": str(path.relative_to(root)),
                **result["problems"][0]})
    return {"checked": checked, "problems": problems,
            "ok": not problems}
