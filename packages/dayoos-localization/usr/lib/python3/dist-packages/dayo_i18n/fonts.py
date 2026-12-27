"""Global font & script support detection (Phase 24, §8).

Detection scans font directories (and `fc-list` when
present) for the family *names* each script needs. A
language whose script families are absent is reported
with a missing-glyph risk and the concrete Debian
packages that provide them — Dayo never downloads fonts
silently and never deletes system fonts.
"""

import re
import shutil
import subprocess
from pathlib import Path

SCRIPT_FAMILIES = {
    "Latn": (["Noto Sans", "DejaVu Sans"],
             ["fonts-noto-core", "fonts-dejavu-core"]),
    "Cyrl": (["Noto Sans"], ["fonts-noto-core"]),
    "Jpan": (["Noto Sans CJK JP", "Noto Sans CJK",
              "Noto Sans JP"], ["fonts-noto-cjk"]),
    "Kore": (["Noto Sans CJK KR", "Noto Sans CJK",
              "Noto Sans KR"], ["fonts-noto-cjk"]),
    "Hans": (["Noto Sans CJK SC", "Noto Sans CJK",
              "Noto Sans SC"], ["fonts-noto-cjk"]),
    "Hant": (["Noto Sans CJK TC", "Noto Sans CJK",
              "Noto Sans TC"], ["fonts-noto-cjk"]),
    "Arab": (["Noto Sans Arabic", "Noto Kufi Arabic",
              "Noto Naskh Arabic"], ["fonts-noto-core"]),
    "Deva": (["Noto Sans Devanagari",
              "Noto Serif Devanagari"],
             ["fonts-noto-core"]),
    "Thai": (["Noto Sans Thai", "Noto Serif Thai"],
             ["fonts-noto-core"]),
    "Hebr": (["Noto Sans Hebrew"], ["fonts-noto-core"]),
    "Emoji": (["Noto Color Emoji"],
              ["fonts-noto-color-emoji"]),
}

FONT_EXTENSIONS = (".ttf", ".otf", ".ttc", ".woff", ".woff2")


def _normalize(name):
    return re.sub(r"[^a-z0-9]", "",
                  (name or "").lower())


def default_font_roots():
    return [Path("/usr/share/fonts"),
            Path.home() / ".fonts",
            Path.home() / ".local/share/fonts",
            Path.home() / ".local/share/fonts"]


def _scan_dir(root):
    found = set()
    if not Path(root).is_dir():
        return found
    for path in Path(root).rglob("*"):
        if path.is_file() and path.suffix.lower() \
                in FONT_EXTENSIONS:
            found.add(_normalize(path.name))
    return found


def _scan_fc_list():
    found = set()
    tool = shutil.which("fc-list")
    if not tool:
        return found
    try:
        proc = subprocess.run([tool, ":", "family"],
                              capture_output=True, text=True,
                              timeout=20)
        for line in proc.stdout.splitlines():
            found.add(_normalize(line.strip()))
    except (OSError, subprocess.SubprocessError):
        pass
    return found


def detected_families(roots=None, use_fc=True):
    names = set()
    for root in (roots or default_font_roots()):
        names |= _scan_dir(root)
    if use_fc:
        names |= _scan_fc_list()
    return names


def family_present(family, detected):
    key = _normalize(family)
    return any(key in name for name in detected)


def script_report(language_code, roots=None):
    from .locales import language_info  # noqa: PLC0415
    info = language_info(language_code)
    detected = detected_families(roots)
    scripts = list(info["scripts"])
    # zh covers both Hans and Hant in practice.
    if info["code"] == "zh":
        scripts = ["Hans", "Hant"]
    report = []
    missing_packages = set()
    for script in scripts + ["Emoji"]:
        families, packages = SCRIPT_FAMILIES.get(
            script, ([], []))
        present = [f for f in families
                   if family_present(f, detected)]
        entry = {"script": script,
                 "families_found": present,
                 "ok": bool(present),
                 "packages": packages}
        if not present:
            missing_packages.update(packages)
            entry["detail"] = \
                "no font family detected — glyphs may " \
                "show as boxes (tofu) for this script"
        report.append(entry)
    return {
        "language": info["code"],
        "endonym": info["endonym"],
        "scripts": report,
        "missing_glyph_risk": any(not r["ok"]
                                  for r in report),
        "suggested_packages": sorted(missing_packages),
        "detail": "detection by font filenames "
                  "(and fc-list when present); install "
                  "suggested packages via App Center — "
                  "Dayo changes no system fonts itself",
    }


def dpkg_installed(package):
    """True/False/None(unknown) via dpkg-query."""
    if not shutil.which("dpkg-query"):
        return None
    try:
        proc = subprocess.run(
            ["dpkg-query", "-W", "-f=${Status}", package],
            capture_output=True, text=True, timeout=15)
        return "install ok installed" in proc.stdout
    except (OSError, subprocess.SubprocessError):
        return None
