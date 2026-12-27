"""Diagnostic report generator (Phase 27 §17).

Builds one report dict from selectable sections
(os/hardware/boot/services/resources/storage/network/
errors/findings), redacts every string leaf (secrets
never leave the machine in a report), and renders
TXT/JSON/HTML. PDF is produced only when a converter
(pandoc/wkhtmltopdf/weasyprint module) exists on the
system — otherwise an honest not-supported. Reports
are previewed before export (CLI prints first); Dayo
never uploads them.
"""

import html
import json
import shutil
import subprocess
import time
from pathlib import Path

from . import audit, logs as _logs

PDF_TOOLS = ("pandoc", "wkhtmltopdf")

ALL_SECTIONS = ("os", "hardware", "boot", "services",
                "resources", "storage", "network",
                "errors", "findings")


class ReportError(Exception):
    pass


def redact_obj(obj):
    if isinstance(obj, str):
        return _logs.redact(obj)
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact_obj(v) for v in obj]
    return obj


def render_txt(report):
    lines = [
        "Dayo OS Diagnostic Report",
        f"Generated: {report.get('generated_at')}",
        f"Host: {report.get('hostname')}  "
        f"Kernel: {report.get('kernel')}",
        "=" * 60, ""]
    for section in ALL_SECTIONS:
        if section not in report.get("sections", {}):
            continue
        lines.append(f"## {section.upper()}")
        lines.append(json.dumps(
            report["sections"][section], indent=2,
            default=str)[:6000])
        lines.append("")
    lines.append(
        "Redaction: secret-shaped values are replaced "
        "with [redacted]. Review before sharing.")
    return "\n".join(lines)


def render_html(report):
    body = []
    body.append("<h1>Dayo OS Diagnostic Report</h1>")
    body.append(f"<p>Generated: {html.escape(str(report.get('generated_at')))}"
                f" · Host: {html.escape(str(report.get('hostname')))}"
                f" · Kernel: {html.escape(str(report.get('kernel')))}</p>")
    for section in ALL_SECTIONS:
        if section not in report.get("sections", {}):
            continue
        body.append(f"<h2>{html.escape(section.upper())}</h2>")
        body.append("<pre>" + html.escape(json.dumps(
            report["sections"][section], indent=2,
            default=str)[:8000]) + "</pre>")
    body.append("<p>Secret-shaped values are redacted. "
                "Review before sharing.</p>")
    return ("<!DOCTYPE html><html><head><meta charset="
            "\"utf-8\"><title>Dayo OS Diagnostic "
            "Report</title></head><body>"
            + "\n".join(body) + "</body></html>\n")


def pdf_support():
    tools = {t: shutil.which(t) for t in PDF_TOOLS}
    try:
        import weasyprint  # noqa: F401
        tools["weasyprint"] = "module"
    except Exception:  # noqa: BLE001
        tools["weasyprint"] = None
    return {"available": any(tools.values()),
            "tools": tools}


def build_report(sections_payload, selected=None):
    """sections_payload: {section: data}. selected:
    subset or None=all available."""
    available = [s for s in ALL_SECTIONS
                 if s in sections_payload]
    chosen = available if selected is None else [
        s for s in selected if s in sections_payload]
    unknown = [s for s in (selected or [])
               if s not in ALL_SECTIONS]
    if unknown:
        raise ReportError(
            f"unknown report section(s): "
            f"{', '.join(unknown)} (choose from: "
            f"{', '.join(ALL_SECTIONS)})")
    report = {
        "generated_at": time.strftime(
            "%Y-%m-%dT%H:%M:%S%z", time.gmtime()),
        "hostname": sections_payload.get("_hostname"),
        "kernel": sections_payload.get("_kernel"),
        "sections": {s: sections_payload[s]
                     for s in chosen},
        "sections_included": chosen,
        "sections_skipped": [s for s in available
                             if s not in chosen],
    }
    return redact_obj(report)


def render(report, fmt):
    fmt = str(fmt or "txt").lower().lstrip(".")
    if fmt == "txt":
        return {"format": "txt",
                "content": render_txt(report)}
    if fmt == "json":
        return {"format": "json",
                "content": json.dumps(report, indent=2,
                                      default=str)}
    if fmt == "html":
        return {"format": "html",
                "content": render_html(report)}
    if fmt == "pdf":
        support = pdf_support()
        if not support["available"]:
            return {"format": "pdf",
                    "available": False,
                    "detail": "no PDF converter found "
                              "(pandoc/wkhtmltopdf/"
                              "weasyprint absent); "
                              "export TXT/HTML/JSON or "
                              "print HTML to PDF"}
        return {"format": "pdf", "available": True,
                "detail": "converter present: "
                          + ", ".join(k for k, v in
                                      support["tools"].items()
                                      if v)
                          + "; render HTML then convert "
                            "with that tool"}
    raise ReportError(
        f"unsupported format {fmt!r} (txt/json/html/pdf)")


def export(report, path, fmt=None):
    target = Path(path)
    fmt = fmt or target.suffix.lstrip(".") or "txt"
    if fmt == "pdf":
        rendered = render(report, "pdf")
        if not rendered.get("available"):
            raise ReportError(rendered["detail"])
        raise ReportError(
            "PDF export needs an external converter "
            "step; export HTML and convert, or install "
            "pandoc (App Center)")
    rendered = render(report, fmt)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rendered["content"])
    audit.record("report.export", str(target),
                 format=fmt,
                 sections=",".join(
                     report.get("sections_included", [])))
    return {"exported": str(target),
            "format": fmt,
            "bytes": len(rendered["content"]),
            "sections": report.get("sections_included"),
            "note": "local file only — review before "
                    "sharing anywhere"}
