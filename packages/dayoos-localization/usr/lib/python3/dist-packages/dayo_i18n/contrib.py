"""Translation contribution tooling (Phase 24, §13).

Reports over the centralized catalogs: per-language
coverage, missing/fuzzy/duplicate keys, extra keys,
plural-form completeness against the language's CLDR
order, and placeholder consistency (%s/%d/%{name}
mismatch vs the English master) — the checks a review
workflow (e.g. Weblate-backed) needs before unreviewed
translations could ever touch critical strings. Dayo
never auto-accepts community translations into installer
or security messages; those stay master-only until
reviewed (documented gate).
"""

import re
from pathlib import Path

from . import catalog as _catalog
from .locales import PLURAL_ORDERS, language_info
from .translate import catalog_dirs, share_dir

_PLACEHOLDER_RE = re.compile(
    r"%(?:\(([^)]+)\))?[#0\- +]*\d*(?:\.\d+)?[diouxXeEfFgGcrs%]"
    r"|\{([A-Za-z_][A-Za-z0-9_]*)\}")


def placeholders(text):
    found = []
    for match in _PLACEHOLDER_RE.finditer(text or ""):
        named = match.group(1) or match.group(2)
        if named == "%":
            continue
        found.append(named or match.group(0)
                     .rstrip("diouxXeEfFgGcrsa"))
    # Normalize positional verbs to their type letter.
    normalized = []
    for item in found:
        if item and item[0] == "%":
            normalized.append(item[-1])
        else:
            normalized.append(item)
    return sorted(normalized)


def _plural_forms_expected(lang):
    group = language_info(lang)["plural_group"]
    return PLURAL_ORDERS.get(group, ["one", "other"])


def analyze(lang_tag, parsed, master):
    master_keys = {k for k in master["entries"]
                   if k[1] != ""}
    lang_keys = {k for k in parsed["entries"]
                 if k[1] != ""}
    missing, fuzzy, plural_incomplete = [], [], []
    mismatches = []
    expected_forms = len(_plural_forms_expected(
        lang_tag.split("_")[0]))
    for key in sorted(master_keys):
        master_rec = master["entries"][key]
        record = parsed["entries"].get(key)
        if record is None or not any(record["strings"]):
            missing.append(key[1])
            continue
        if key in parsed["fuzzy"]:
            fuzzy.append(key[1])
        if master_rec["plural"] is not None:
            nonempty = [s for s in record["strings"] if s]
            if len(nonempty) < expected_forms:
                plural_incomplete.append(key[1])
        en_ph = placeholders(
            master_rec["strings"][0]
            if master_rec["strings"] else "")
        lang_ph = placeholders(
            record["strings"][0]
            if record["strings"] else "")
        if en_ph != lang_ph:
            mismatches.append({
                "msgid": key[1][:80],
                "english": en_ph, "translation": lang_ph})
    done, total, pct = _catalog.coverage(parsed, master)
    return {
        "language": lang_tag,
        "coverage_percent": pct,
        "translated": done, "total": total,
        "missing": missing,
        "fuzzy": fuzzy,
        "extra_keys": sorted(k[1] for k in
                             (lang_keys - master_keys)),
        "duplicates": parsed.get("duplicates") or [],
        "plural_incomplete": plural_incomplete,
        "placeholder_mismatches": mismatches,
        "header": {k: parsed["header"].get(k)
                   for k in ("Language", "Version",
                             "Plural-Forms")},
    }


def full_report(dirs=None, share_root=None):
    dirs = dirs or catalog_dirs()
    root = Path(share_root) if share_root else share_dir()
    master_path = root / "en.po"
    if not master_path.is_file():
        return {"error": f"master catalog missing: "
                         f"{master_path}"}
    master = _catalog.load_po_file(master_path)
    reports = {}
    seen = set()
    for directory in dirs:
        if not Path(directory).is_dir():
            continue
        for po in sorted(Path(directory).glob("*.po")):
            lang = po.stem
            if lang in seen:
                continue
            seen.add(lang)
            parsed = _catalog.load_po_file(po)
            reports[lang] = analyze(lang, parsed, master)
    return {
        "master_keys": len([k for k in master["entries"]
                            if k[1] != ""]),
        "languages": reports,
        "detail": "fuzzy entries count as missing; "
                  "placeholder mismatches block review; "
                  "coverage is computed, never claimed",
    }
