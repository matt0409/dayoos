"""PO catalog parser + fallback chain (Phase 24, §4).

Minimal stdlib PO parser (msgfmt is not in the sandbox):
handles msgid/msgid_plural/msgstr[n], msgctxt, multiline
strings, comments incl. fuzzy flags, and the header
entry ("" msgid). Plural selection uses built-in CLDR
category rules per language (header Plural-Forms is
parsed for reference and validated for shape).

Fallback chain: exact (fil_PH) → language (fil) → en.
Fuzzy entries are treated as untranslated (standard
gettext behaviour) — documented in results.
"""

import re
from pathlib import Path

from . import MASTER_LANG
from .locales import plural_category, plural_index


class CatalogError(Exception):
    pass


def _unescape(text):
    out = []
    escapes = {"n": "\n", "t": "\t", "r": "\r",
               '"': '"', "\\": "\\"}
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            out.append(escapes.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _extract_strings(line):
    return "".join(_unescape(m) for m in _STRING_RE.findall(line))


def parse_po(text):
    """Parse PO text → {entries, header, fuzzy, duplicates}.

    entries: {(context|None, msgid): {"plural": msgid_plural
    or None, "strings": [str, ...] (index = plural form)}}
    """
    entries = {}
    header = {}
    fuzzy = set()
    duplicates = []
    current = {"context": None, "msgid": None,
               "plural": None, "strings": {},
               "fuzzy": False}
    mode = None  # msgid | plural | msgstr[i] | ctxt

    def flush():
        if current["msgid"] is None:
            return
        key = (current["context"], current["msgid"])
        if key in entries:
            duplicates.append(current["msgid"])
            return
        record = {"plural": current["plural"],
                  "strings": [current["strings"].get(i, "")
                              for i in sorted(
                                  current["strings"])]}
        if current["msgid"] == "":
            raw = record["strings"][0] if \
                record["strings"] else ""
            for line in raw.splitlines():
                if ":" in line:
                    name, value = line.split(":", 1)
                    header[name.strip()] = value.strip()
        entries[key] = record
        if current["fuzzy"]:
            fuzzy.add(key)

    def reset():
        current.update({"context": None, "msgid": None,
                        "plural": None, "strings": {},
                        "fuzzy": False})

    # A "#, fuzzy" comment *between* entries (after the
    # blank-line separator) belongs to the NEXT entry;
    # one inside an entry belongs to that entry.
    pending_fuzzy = False
    between_entries = True
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if current["msgid"] is not None:
                between_entries = True
            continue
        if line.startswith("#~"):
            continue  # obsolete entry line
        if line.startswith("#,"):
            if "fuzzy" in line:
                if between_entries:
                    pending_fuzzy = True
                else:
                    current["fuzzy"] = True
            continue
        if line.startswith("#"):
            continue
        if line.startswith("msgctxt"):
            flush(); reset()
            current["fuzzy"] = pending_fuzzy
            pending_fuzzy = False
            between_entries = False
            mode = "ctxt"
            current["context"] = _extract_strings(line)
            continue
        if line.startswith("msgid_plural"):
            mode = "plural"
            current["plural"] = _extract_strings(line)
            continue
        if line.startswith("msgid"):
            flush(); reset()
            current["fuzzy"] = pending_fuzzy
            pending_fuzzy = False
            between_entries = False
            mode = "msgid"
            current["msgid"] = _extract_strings(line)
            continue
        match = re.match(r"msgstr(?:\[(\d+)\])?\s*(.*)$", line)
        if match:
            index = int(match.group(1)) if match.group(1) \
                else 0
            mode = ("str", index)
            current["strings"][index] = _extract_strings(line)
            continue
        if line.startswith('"'):
            value = _extract_strings(line)
            if mode == "msgid":
                current["msgid"] = (current["msgid"] or "") \
                    + value
            elif mode == "plural":
                current["plural"] = (current["plural"] or "") \
                    + value
            elif mode == "ctxt":
                current["context"] = (current["context"] or "") \
                    + value
            elif isinstance(mode, tuple):
                current["strings"][mode[1]] += value
            continue
    flush()
    return {"entries": entries, "header": header,
            "fuzzy": fuzzy, "duplicates": duplicates}


def load_po_file(path):
    return parse_po(Path(path).read_text(
        encoding="utf-8", errors="replace"))


class CatalogChain:
    """Fallback chain of parsed catalogs for one user."""

    def __init__(self, catalogs):
        """catalogs: ordered list of (lang_tag, parsed)."""
        self.catalogs = catalogs
        self.missing_keys = []

    def _lookup(self, msgid, context=None):
        for _tag, parsed in self.catalogs:
            key = (context, msgid)
            record = parsed["entries"].get(key)
            if record is None:
                continue
            if key in parsed["fuzzy"]:
                continue
            strings = record["strings"]
            if strings and strings[0]:
                return record
        return None

    def translate(self, msgid, n=None, context=None):
        record = self._lookup(msgid, context)
        if record is None:
            if msgid not in self.missing_keys:
                self.missing_keys.append(msgid)
            return msgid
        strings = record["strings"]
        if record["plural"] is not None and n is not None:
            lang = self._primary_lang()
            category = plural_category(lang, n)
            index = plural_index(lang, category)
            if index < len(strings) and strings[index]:
                return strings[index]
            if strings and strings[0]:
                return strings[0]
            return msgid
        return strings[0] if strings else msgid

    def _primary_lang(self):
        for tag, _parsed in self.catalogs:
            base = tag.split("_")[0].split("-")[0]
            if base != MASTER_LANG:
                return base
        return MASTER_LANG



def chain_tags(preferred):
    """fil_PH -> [fil_PH, fil, en]; falls back to en."""
    if isinstance(preferred, str):
        preferred = [preferred]
    tags = []
    for lang in preferred or []:
        normalized = str(lang).replace("-", "_")
        if normalized not in tags:
            tags.append(normalized)
        base = normalized.split("_")[0]
        if base != normalized and base not in tags:
            tags.append(base)
    if MASTER_LANG not in tags:
        tags.append(MASTER_LANG)
    return tags


def find_catalogs(preferred, catalog_dirs):
    """Locate <tag>.po in dirs (first hit per tag wins).

    catalog_dirs in priority order (user dir before
    system dir). Returns CatalogChain (possibly with only
    the master catalog, never empty)."""
    by_tag = {}
    for tag in chain_tags(preferred):
        for directory in catalog_dirs:
            candidate = Path(directory) / f"{tag}.po"
            if candidate.is_file():
                try:
                    by_tag[tag] = load_po_file(candidate)
                except (OSError, CatalogError):
                    by_tag[tag] = {"entries": {},
                                   "header": {},
                                   "fuzzy": set(),
                                   "duplicates": []}
                break
    ordered = [(tag, by_tag[tag]) for tag in chain_tags(preferred)
               if tag in by_tag]
    if not ordered:
        ordered = [(MASTER_LANG,
                    {"entries": {}, "header": {},
                     "fuzzy": set(), "duplicates": []})]
    return CatalogChain(ordered)


def coverage(parsed, master):
    """(translated, total, percent) — fuzzy counts missing."""
    master_keys = [k for k in master["entries"]
                   if k[1] != ""]
    total = len(master_keys)
    if total == 0:
        return 0, 0, 100
    done = 0
    for key in master_keys:
        record = parsed["entries"].get(key)
        if record is None or key in parsed["fuzzy"]:
            continue
        if record["strings"] and record["strings"][0]:
            done += 1
    return done, total, round(100 * done / total)
