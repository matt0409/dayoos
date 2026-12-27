"""Runtime translator (§4): the `tr()` Dayo apps call.

Chain: user-installed catalogs (data home) → system
catalogs (usr/share/dayoos-i18n) → English master.
Missing keys fall back to the msgid (English) and are
remembered for coverage reports. Formatting uses
%-style placeholders kept identical across translations
(enforced by contrib checks).
"""

import sys
from pathlib import Path

from . import catalog, config as _cfg


def share_dir():
    here = Path(__file__).resolve()
    candidates = [
        Path("/usr/share/dayoos-i18n"),
        here.parents[4] / "share" / "dayoos-i18n",
        here.parents[2] / "share" / "dayoos-i18n",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


def user_catalog_dir():
    return _cfg.data_home() / "catalogs"


def catalog_dirs():
    return [user_catalog_dir(), share_dir()]


class Translator:
    def __init__(self, preferred_languages=None,
                 dirs=None):
        if preferred_languages is None:
            state = _cfg.load_state()
            preferred_languages = state.get("languages") \
                or ["en"]
        self.languages = list(preferred_languages)
        self.chain = catalog.find_catalogs(
            self.languages, dirs or catalog_dirs())

    def tr(self, msgid, n=None, context=None, **fmt):
        text = self.chain.translate(msgid, n=n,
                                    context=context)
        if fmt:
            try:
                text = text % fmt
            except (TypeError, ValueError, KeyError):
                pass
        elif "%" in text and n is not None:
            try:
                text = text % {"n": n}
            except (TypeError, ValueError, KeyError):
                pass
        return text

    def ngettext(self, singular, plural, n, **fmt):
        fmt.setdefault("n", n)
        text = self.chain.translate(singular, n=n)
        if text == singular and n != 1:
            text = self.chain.translate(plural, n=n)
            if text == plural:
                text = plural
        try:
            return text % fmt
        except (TypeError, ValueError, KeyError):
            return text

    def coverage(self):
        master = None
        for tag, parsed in self.chain.catalogs:
            if tag == "en":
                master = parsed
        results = {}
        for tag, parsed in self.chain.catalogs:
            if master is not None:
                done, total, pct = catalog.coverage(
                    parsed, master)
                results[tag] = {"translated": done,
                                "total": total,
                                "percent": pct}
        return results


_default = None


def get_translator():
    global _default
    if _default is None:
        _default = Translator()
    return _default


def tr(msgid, **kwargs):
    return get_translator().tr(msgid, **kwargs)


def reset_translator():
    global _default
    _default = None


def install_languages(languages):
    """Rebuild the default translator for a new chain."""
    global _default
    _default = Translator(languages)
    return _default
