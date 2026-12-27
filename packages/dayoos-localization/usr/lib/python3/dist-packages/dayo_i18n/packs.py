"""Language pack manager (Phase 24, §6).

Dayo catalog packs (PO bundles) install into the user's
catalog dir ONLY after SHA-256 verification against the
bundled manifest; removal deletes only manifest-recorded
files. Translation packages never carry scripts — the
installer copies data files and nothing else executes.

System packs (Debian `locales`, font packages, IMEs) are
detected read-only (dpkg-query/apt-cache policy) and
guided to the App Center / apt — Dayo never silently
installs system packages on a language change.
"""

import hashlib
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import audit, config as _cfg
from .fonts import dpkg_installed
from .translate import share_dir, user_catalog_dir

PACK_MANIFEST = "packs.json"
INSTALLED_MANIFEST = "installed-packs.json"


class PackError(Exception):
    pass


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bundled_packs(share_root=None):
    root = Path(share_root) if share_root else share_dir()
    manifest_path = root / PACK_MANIFEST
    if not manifest_path.is_file():
        return {}
    try:
        data = json.loads(manifest_path.read_text())
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _installed_manifest():
    path = user_catalog_dir() / INSTALLED_MANIFEST
    if path.is_file():
        try:
            data = json.loads(path.read_text())
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    return {}


def _save_installed_manifest(data):
    path = user_catalog_dir() / INSTALLED_MANIFEST
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))


def list_packs(share_root=None, coverage_fn=None):
    bundled = bundled_packs(share_root)
    installed = _installed_manifest()
    packs = []
    for lang, info in sorted(bundled.items()):
        entry = {"language": lang,
                 "version": info.get("version"),
                 "bundled": True,
                 "installed": lang in installed,
                 "files": list((info.get("files") or {})),
                 "coverage": None}
        if coverage_fn:
            entry["coverage"] = coverage_fn(lang)
            entry["coverage_percent"] = entry["coverage"]
        packs.append(entry)
    return {"packs": packs,
            "detail": "bundled Dayo packs verify by "
                      "SHA-256 before install; system "
                      "language/font/IME packages are "
                      "guided via App Center (see "
                      "system_pack_status)"}


def install_pack(lang, confirm=False, share_root=None,
                 dest_dir=None, opener=None):
    if not confirm:
        raise PackError(
            "pack installation requires explicit "
            "confirmation")
    bundled = bundled_packs(share_root)
    info = bundled.get(lang)
    if info is None:
        raise PackError(f"no bundled pack for {lang!r}")
    root = Path(share_root) if share_root else share_dir()
    dest = Path(dest_dir) if dest_dir else user_catalog_dir()
    dest.mkdir(parents=True, exist_ok=True)
    installed_files = []
    for relpath, expected_hash in (info.get("files")
                                   or {}).items():
        src = root / relpath
        if not src.is_file():
            raise PackError(
                f"pack file missing: {relpath} — install "
                f"refused (integrity)")
        actual = _sha256(src)
        if actual != expected_hash:
            raise PackError(
                f"SHA-256 mismatch for {relpath}: "
                f"expected {expected_hash[:12]}… got "
                f"{actual[:12]}… — install refused")
        target = dest / Path(relpath).name
        shutil.copy2(src, target)
        installed_files.append(target.name)
    manifest = _installed_manifest()
    manifest[lang] = {"version": info.get("version"),
                      "files": installed_files}
    _save_installed_manifest(manifest)
    audit.record("pack.installed", lang,
                 files=len(installed_files))
    return {"installed": True, "language": lang,
            "files": installed_files,
            "detail": "verified by SHA-256; restart apps "
                      "to pick up the pack"}


def remove_pack(lang, confirm=False, dest_dir=None):
    if not confirm:
        raise PackError(
            "pack removal requires explicit confirmation")
    manifest = _installed_manifest()
    entry = manifest.get(lang)
    if entry is None:
        raise PackError(
            f"pack {lang!r} is not installed by Dayo — "
            f"refusing to delete other files")
    dest = Path(dest_dir) if dest_dir else user_catalog_dir()
    removed = []
    for name in entry.get("files") or []:
        target = dest / name
        if target.is_file():
            target.unlink()
            removed.append(name)
    del manifest[lang]
    _save_installed_manifest(manifest)
    audit.record("pack.removed", lang)
    return {"removed": removed, "language": lang}


def installed_files(lang):
    """Files Dayo installed for `lang` ([] if none)."""
    entry = _installed_manifest().get(lang) or {}
    return list(entry.get("files") or [])


SYSTEM_PACKAGES = {
    "locales": "glibc locales (locale generation data)",
    "fonts-noto-cjk": "CJK unified fonts",
    "fonts-noto-core": "Noto core (Arabic/Devanagari/Thai/…)",
    "fonts-noto-color-emoji": "color emoji",
    "ibus": "IBus input method framework",
    "fcitx5": "Fcitx5 input method framework",
    "language-pack-gnome-de": "example GNOME de pack "
                              "(Debian: usually unneeded)",
}


def system_pack_status(packages=None):
    """Read-only detection via dpkg-query (no installs)."""
    result = {}
    for package, purpose in (packages or SYSTEM_PACKAGES).items():
        result[package] = {
            "purpose": purpose,
            "installed": dpkg_installed(package),
        }
    if shutil.which("apt-cache"):
        result["_apt_cache_present"] = True
    return {"packages": result,
            "detail": "install via Dayo App Center search "
                      "(real apt transactions with your "
                      "confirmation); Dayo never installs "
                      "system packs silently"}


def apt_candidate(package):
    if not shutil.which("apt-cache"):
        return None
    try:
        proc = subprocess.run(
            ["apt-cache", "policy", package],
            capture_output=True, text=True, timeout=20)
        for line in proc.stdout.splitlines():
            if line.strip().startswith("Candidate:"):
                value = line.split(":", 1)[1].strip()
                return value if value != "(none)" else None
    except (OSError, subprocess.SubprocessError):
        pass
    return None
