"""RTL support helpers (Phase 24, §7).

Direction registry (ar/he/fa/ur), Unicode bidi run
wrapping for mixed-direction text (LRM/RLM marks around
strong runs — the Unicode Bidirectional Algorithm proper
is implemented by Qt/GTK text stacks; this helper covers
plain-text contexts like notifications and reports),
and directional icon/icon-name mirroring guidance.
Live widget mirroring in KDE apps is the toolkit's job
(Qt layoutDirection); the Language Center switches it
when an RTL language is active.
"""

import unicodedata

RTL_CODES = {"ar", "he", "fa", "ur"}
LRM = "\u200e"
RLM = "\u200f"


def is_rtl(code):
    base = str(code).split("_")[0].split("-")[0]
    return base in RTL_CODES


def _strong_class(ch):
    bidi = unicodedata.bidirectional(ch)
    if bidi == "L":
        return "L"
    if bidi in ("R", "AL"):
        return "R"
    return None


def bidi_wrap(text):
    """Wrap maximal strong-direction runs in LRM/RLM when
    the text mixes directions. Pure-LTR or pure-RTL text
    is returned with a single leading mark only."""
    if not text:
        return text
    classes = [_strong_class(ch) for ch in text]
    strong = [c for c in classes if c]
    if not strong:
        return text
    if len(set(strong)) == 1:
        mark = RLM if strong[0] == "R" else LRM
        return mark + text
    out = []
    current = None
    run = []
    runs = []
    for ch, cls in zip(text, classes):
        if cls is not None and cls == current:
            run.append(ch)
        elif cls is not None:
            if run:
                runs.append((current, "".join(run)))
            current, run = cls, [ch]
        else:
            if run:
                runs.append((current, "".join(run)))
                current, run = None, []
            runs.append((None, ch))
    if run:
        runs.append((current, "".join(run)))
    for cls, chunk in runs:
        if cls == "L":
            out.append(LRM + chunk + LRM)
        elif cls == "R":
            out.append(RLM + chunk + RLM)
        else:
            out.append(chunk)
    return "".join(out)


DIRECTIONAL_ICONS = {
    "back": {"ltr": "go-previous", "rtl": "go-next"},
    "forward": {"ltr": "go-next", "rtl": "go-previous"},
    "start": {"ltr": "go-first", "rtl": "go-last"},
    "end": {"ltr": "go-last", "rtl": "go-first"},
    "previous": {"ltr": "arrow-left", "rtl": "arrow-right"},
    "next": {"ltr": "arrow-right", "rtl": "arrow-left"},
}


def directional_icon(name, code):
    entry = DIRECTIONAL_ICONS.get(name)
    if entry is None:
        return name
    return entry["rtl" if is_rtl(code) else "ltr"]


def layout_direction(code):
    """Qt layout direction name for a language code."""
    return "RightToLeft" if is_rtl(code) else "LeftToRight"
