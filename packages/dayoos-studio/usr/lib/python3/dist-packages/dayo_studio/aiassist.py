"""AI developer assistance — local-first (Phase 28 §11).

Code explanation from AST (no execution, no network),
build-error classification from tracebacks, permission
reviews in plain language, component snippet generation
for the designer, and unittest skeleton generation.
Optional free-text explanation delegates to Phase 17
`dayo_ai` only when the user opts in (consent flag) and
a provider is configured; everything else works fully
offline. AI output is always reviewable text — Studio
never applies it silently and never executes it.
"""

import ast
import re
import sys
from pathlib import Path

from . import deps as _deps, designer, sdkaccess

_ERROR_PATTERNS = [
    (r"ModuleNotFoundError|ImportError",
     "A module could not be imported.",
     "Install the package, or declare it in dayo.json "
     "dependencies and check the spelling/import path."),
    (r"SyntaxError|IndentationError",
     "The Python syntax is invalid at the flagged "
     "line (often indentation after generated code).",
     "Open the file at that line; check indentation "
     "and brackets."),
    (r"FileNotFoundError",
     "A required file does not exist at runtime.",
     "Check the entry_point path in dayo.json and "
     "that resources are copied by your build."),
    (r"NameError",
     "A name was used before being defined.",
     "Check imports and definition order near the "
     "flagged line."),
    (r"TypeError",
     "Wrong type of argument/value was used.",
     "Read the expected type in the message and "
     "match the call site."),
    (r"PermissionError",
     "The OS refused access (ownership/permissions).",
     "Do not chmod system paths; check the file "
     "owner and your declared permissions."),
    (r"validation failed|ManifestError|errors",
     "Project validation failed before building.",
     "Run `dayo-studio validate` and fix the listed "
     "manifest errors first."),
]


def explain_code(source, filename="main.py"):
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False,
                "summary": f"Cannot parse {filename}: "
                           f"{exc.msg} (line "
                           f"{exc.lineno})",
                "outline": []}
    doc = ast.get_docstring(tree) or ""
    classes = [n.name for n in ast.walk(tree)
               if isinstance(n, ast.ClassDef)]
    functions = [n.name for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef,
                                   ast.AsyncFunctionDef))]
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(a.name.split(".")[0]
                           for a in node.names)
        elif isinstance(node, ast.ImportFrom) \
                and node.module:
            imports.add(node.module.split(".")[0])
    lines = [
        f"{filename}: {len(source.splitlines())} lines",
    ]
    if doc:
        lines.append(f"Module docstring: {doc[:160]}")
    if classes:
        lines.append("Classes: " + ", ".join(classes))
    if functions:
        lines.append(
            "Functions: " + ", ".join(functions[:12])
            + (f" (+{len(functions) - 12} more)"
               if len(functions) > 12 else ""))
    if imports:
        lines.append(
            "Imports: " + ", ".join(sorted(imports)))
    return {"ok": True, "summary": "\n".join(lines),
            "classes": classes, "functions": functions,
            "imports": sorted(imports),
            "docstring": doc}


def explain_build_error(output):
    text = str(output or "")
    matched = []
    for pattern, explanation, suggestion in \
            _ERROR_PATTERNS:
        if re.search(pattern, text):
            matched.append({
                "explanation": explanation,
                "suggestion": suggestion})
    tail = text.strip().splitlines()[-3:]
    return {"matched": matched,
            "tail": tail,
            "note": "classification only — nothing "
                    "was executed or changed"}


def scaffold_tests(module_source, module_name="main"):
    """Generate a unittest skeleton (review before use)."""
    info = explain_code(module_source,
                        f"{module_name}.py")
    funcs = [f for f in info.get("functions", [])
             if not f.startswith("_")]
    lines = [
        '"""Generated test skeleton by Dayo Studio.',
        "",
        "Review and fill in the TODO assertions —",
        "generated tests never assert anything about",
        "behaviour they have not verified.",
        '"""',
        "",
        "import unittest",
        "",
        f"# from src.{module_name} import (...)"
        "  # uncomment after review",
        "",
        "",
        f"class Test{module_name.title()}Scaffold"
        "(unittest.TestCase):",
    ]
    if not funcs:
        lines.append(
            "    def test_placeholder(self):")
        lines.append(
            "        self.skipTest('no public "
            "functions found to scaffold')")
    for fn in funcs[:12]:
        lines.append(f"    def test_{fn}(self):")
        lines.append(
            f"        # TODO: call {fn}() and assert "
            "its contract")
        lines.append("        self.skipTest("
                     "'skeleton TODO')")
        lines.append("")
    lines.append("")
    lines.append("if __name__ == '__main__':")
    lines.append("    unittest.main()")
    return {"source": "\n".join(lines),
            "functions": funcs,
            "note": "skeleton only — review before "
                    "running; skips are explicit"}


def suggest_component(ctype, cid=None, text=None):
    """Designer JSON for one component (reviewable)."""
    design = designer.new_design("Snippet", 480, 320)
    props = {}
    if text is not None and ctype in (
            "label", "button", "checkbox"):
        props["text"] = text
    design, comp = designer.add_component(
        design, ctype, cid=cid, properties=props)
    return {"component": comp,
            "apply_with": "dayo-studio design-add "
                          f"{ctype}"
                          + (f" --id {cid}" if cid
                             else "")
                          + " (review the JSON first)",
            "note": "snippet only — nothing applied "
                    "yet"}


def review_permissions_plain(project_dir):
    review = _deps.review_permissions(project_dir)
    lines = []
    for entry in review.get("permissions", []):
        lines.append(
            f"- {entry['permission']}: "
            f"{entry['description']}")
    if review.get("errors"):
        lines.append(
            "Errors: " + "; ".join(review["errors"]))
    if review.get("warnings"):
        lines.append(
            "Warnings: " + "; ".join(
                review["warnings"]))
    return {"summary": "\n".join(lines) or
            "(no permissions declared)",
            "valid": review.get("valid"),
            "source": review.get("source")}


def explain_with_ai(text, consent=False):
    """Optional Phase 17 delegation, consent-gated."""
    if not consent:
        return {"available": False,
                "detail": "LLM explanation is opt-in: "
                          "pass consent=True (CLI "
                          "--ai-consent) after "
                          "reviewing what would be "
                          "sent. Local AST/pattern "
                          "explanations need no "
                          "consent and no network."}
    try:
        import importlib
        ai = importlib.import_module("dayo_ai.engine")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-ai" / "usr" \
            / "lib" / "python3" / "dist-packages"
        if (cand / "dayo_ai").is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                ai = importlib.import_module(
                    "dayo_ai.engine")
            except Exception as exc:  # noqa: BLE001
                return {"available": False,
                        "detail": f"dayo_ai import "
                                  f"failed: {exc}"}
        else:
            return {"available": False,
                    "detail": "dayo_ai not importable"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider "
                              "enabled/configured; "
                              "local explanations "
                              "remain available"}
        result = assistant.ask(
            "Explain this Dayo Studio build/code "
            "output in simple language and suggest "
            "safe next steps. Do not suggest "
            "destructive actions:\n" + str(text)[:3000])
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer")
                      or result.get("text") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "note": "AI text only — review before "
                        "acting; nothing was executed"}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation failed: {exc}"}
