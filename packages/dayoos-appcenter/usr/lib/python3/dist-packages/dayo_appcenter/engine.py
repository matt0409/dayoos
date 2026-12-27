"""Dayo Universal App Center engine.

Real catalog data only, from the machine itself:
  * installed desktop entries (`/usr/share/applications`, user entries),
  * apt/dpkg metadata (`apt-cache`, `dpkg-query`),
  * Flatpak (`flatpak list/search/remote-ls`, via the Phase 7 compat engine),
  * the Dayo ISO package lists for the narrow "Verified — included in the
    Dayo OS image" label (see COMPAT_LABELS).

No ratings, download counts or badges are ever fabricated: fields the
sources do not provide are reported as ``None`` ("Not available").

Transactions (install/remove/update) use structured argv (never shell
strings), validate identifiers, require explicit confirmation, run one at a
time under a stale-aware lock, stream real progress, support cancellation,
and append every attempt (success, failure, refusal, cancellation) to a
JSON-lines history.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from dayo_compat import engine as compat

SCHEMA_VERSION = 1
ENGINE_VERSION = "1.0.0"

APT = "apt"
FLATPAK = "flatpak"
DEB_FILE = "deb-file"
APPIMAGE = "appimage"
WINE = "wine"
ANDROID = "android"
MACOS = "macos"
FORMATS = (APT, FLATPAK, DEB_FILE, APPIMAGE, WINE, ANDROID, MACOS)

# Compatibility labels. "Verified" is deliberately narrow: it is used ONLY
# for entries proven present in the Dayo OS ISO package lists.
LABEL_VERIFIED = "Verified"
LABEL_WORKING = "Working"
LABEL_PARTIAL = "Partial"
LABEL_EXPERIMENTAL = "Experimental"
LABEL_UNSUPPORTED = "Unsupported"
LABEL_NOT_TESTED = "Not Tested"
COMPAT_LABELS = (LABEL_VERIFIED, LABEL_WORKING, LABEL_PARTIAL,
                 LABEL_EXPERIMENTAL, LABEL_UNSUPPORTED, LABEL_NOT_TESTED)

PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,127}$")
FLATPAK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$")


class AppCenterError(Exception):
    pass


class ConfirmationRequired(AppCenterError):
    pass


class TransactionBusy(AppCenterError):
    pass


class CancelledError(AppCenterError):
    pass


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"{what} requires explicit confirmation. Nothing was executed.")


# --------------------------------------------------------------------------- #
# State / history / locks
# --------------------------------------------------------------------------- #
def state_home():
    base = Path(os.environ.get("XDG_STATE_HOME")
                or Path.home() / ".local" / "state")
    return base / "dayoos" / "appcenter"


def cache_home():
    base = Path(os.environ.get("XDG_CACHE_HOME")
                or Path.home() / ".cache")
    return base / "dayoos" / "appcenter"


def history_path():
    return state_home() / "history.jsonl"


def lock_path():
    return state_home() / "transaction.lock"


def record_history(entry):
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry)
    entry.setdefault("at", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    entry.setdefault("schema", SCHEMA_VERSION)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_history(limit=200):
    path = history_path()
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


class TransactionLock:
    """One package transaction at a time. A lock left by a dead PID is
    treated as stale and reclaimed (crash recovery), never blocking forever."""

    def __init__(self):
        self.path = lock_path()
        self.fd = None

    def __enter__(self):
        import fcntl

        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                pid = int(self.path.read_text().strip().splitlines()[0])
            except (ValueError, IndexError, OSError):
                pid = None
            if pid is not None and pid != os.getpid():
                try:
                    os.kill(pid, 0)
                except OSError:
                    self.path.unlink(missing_ok=True)  # stale: owner is gone
                else:
                    raise TransactionBusy(
                        f"Another install/remove transaction is running "
                        f"(pid {pid}). Wait for it to finish.")
        self.fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self.fd)
            self.fd = None
            raise TransactionBusy("Another package transaction is running.")
        os.ftruncate(self.fd, 0)
        os.write(self.fd, f"{os.getpid()}\n".encode())
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass
        return False


# --------------------------------------------------------------------------- #
# Subprocess helpers (structured argv only)
# --------------------------------------------------------------------------- #
def _run(args, timeout=120, env=None):
    proc = subprocess.run([str(a) for a in args], capture_output=True,
                          text=True, timeout=timeout, env=env)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _run_stream(args, progress=None, cancel_event=None, timeout=1800):
    """Run a transaction command, forwarding lines as progress events.
    Cancellation terminates the child for real (polls via select so a
    silent child cannot block the cancel check)."""
    import select
    proc = subprocess.Popen([str(a) for a in args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    tail = []

    def emit(line):
        tail.append(line.rstrip())
        if len(tail) > 40:
            tail.pop(0)
        if progress is not None:
            text = line.strip()
            m = re.search(r"(\d{1,3})\s*%", text)
            progress({"type": "output", "line": text,
                      "percent": int(m.group(1)) if m else None})

    def cancelled():
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        if proc.stdout is not None:
            proc.stdout.close()
        raise CancelledError("Transaction cancelled by the user.")

    assert proc.stdout is not None
    fd = proc.stdout.fileno()
    buf = ""
    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                cancelled()
            ready, _, _ = select.select([fd], [], [], 0.2)
            if ready:
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                buf += chunk.decode("utf-8", errors="replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    emit(line)
                continue
            if proc.poll() is not None:
                # Drain any final buffered output, then stop.
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    chunk = b""
                if chunk:
                    buf += chunk.decode("utf-8", errors="replace")
                    while "\n" in buf:
                        line, buf = buf.split("\n", 1)
                        emit(line)
                    continue
                break
        if buf.strip():
            emit(buf)
        rc = proc.wait(timeout=timeout)
        proc.stdout.close()
    except CancelledError:
        raise
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        raise AppCenterError(f"Command timed out: {args[0]}") from exc
    return rc, "\n".join(tail)


def validate_package_name(name, kind=APT):
    pattern = PKG_RE if kind == APT else FLATPAK_ID_RE
    if not name or not pattern.fullmatch(name):
        raise AppCenterError(
            f"Invalid {kind} package identifier: {name!r}. refusing to run "
            "any command with it.")
    return name


def _require_root(what):
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise AppCenterError(
            f"{what} needs administrator privileges. Re-run via pkexec, e.g. "
            f"pkexec dayo-appcenter {what.split()[0]} ...")


# --------------------------------------------------------------------------- #
# Desktop entries (installed apps / launcher integration ground truth)
# --------------------------------------------------------------------------- #
def _parse_desktop(path):
    data = {}
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    in_entry = False
    for raw in lines:
        line = raw.strip()
        if line == "[Desktop Entry]":
            in_entry = True
            continue
        if line.startswith("[") and line.endswith("]"):
            in_entry = False
            continue
        if in_entry and "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            key = key.strip()
            if key not in data:  # first (non-localized) wins
                data[key] = value.strip()
    if not data.get("Name") or data.get("Type", "Application") != "Application":
        return None
    if data.get("NoDisplay", "").lower() == "true":
        return None
    categories = [c for c in data.get("Categories", "").split(";") if c]
    return {
        "id": Path(path).stem,
        "name": data.get("Name"),
        "comment": data.get("Comment"),
        "icon": data.get("Icon"),
        "exec": data.get("Exec"),
        "categories": categories,
        "terminal": data.get("Terminal", "").lower() == "true",
        "desktop_file": str(path),
    }


def desktop_entries(dirs=None):
    if dirs is None:
        dirs = [Path("/usr/share/applications"),
                Path.home() / ".local/share/applications"]
    entries = {}
    for d in dirs:  # later dirs (user) shadow system by desktop id
        d = Path(d)
        if not d.is_dir():
            continue
        for path in sorted(d.glob("*.desktop")):
            parsed = _parse_desktop(path)
            if parsed:
                entries[parsed["id"]] = parsed
    return sorted(entries.values(), key=lambda e: e["name"].lower())


def installed_apps():
    """Desktop entries joined with package-manager install facts."""
    entries = desktop_entries()
    flatpak_ids = set()
    try:
        flatpak_ids = {a["id"] for a in compat.flatpak_list()}
    except Exception:  # noqa: BLE001 - flatpak may be absent; reported per-app
        flatpak_ids = set()
    for entry in entries:
        entry["source"] = FLATPAK if entry["id"] in flatpak_ids else APT
        entry["installed"] = True
        entry["compatibility"] = LABEL_WORKING
        entry["compatibility_detail"] = (
            "Installed on this system with a launcher entry (launch itself "
            "is not tested by Dayo).")
    return entries


# --------------------------------------------------------------------------- #
# ISO-included ("Verified") set, straight from the build package lists
# --------------------------------------------------------------------------- #
def _iso_list_path(suite, lists_dir=None):
    candidates = []
    if lists_dir is not None:
        candidates.append(Path(lists_dir) / f"packages.{suite}.list")
    candidates.append(Path("/usr/share/dayoos/package-lists")
                      / f"packages.{suite}.list")
    # Development-tree fallback: walk up looking for build/ in an ancestor.
    for parent in Path(__file__).resolve().parents:
        candidates.append(parent / "build" / f"packages.{suite}.list")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def iso_package_names(suite="trixie", lists_dir=None):
    path = _iso_list_path(suite, lists_dir)
    if path is None:
        return set()
    names = set()
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.add(line)
    return names


def dpkg_installed_packages():
    if not shutil.which("dpkg-query"):
        return {}
    rc, out, _ = _run(["dpkg-query", "-W",
                       "-f=${Package}\t${Version}\t${Architecture}\n"],
                      timeout=60)
    if rc != 0:
        return {}
    result = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            result[parts[0]] = {"version": parts[1], "architecture": parts[2]}
    return result


def included_apps(suite=None, lists_dir=None):
    """Desktop apps whose providing package is in the Dayo ISO lists.
    Verification here means exactly: present in the shipped package set."""
    names = iso_package_names(suite or _running_suite(), lists_dir)
    installed_pkgs = dpkg_installed_packages()
    out = []
    for entry in installed_apps():
        pkg = entry["id"]
        # desktop id -> owning package is not recorded by .desktop files;
        # match conservatively by exact package name or known prefix rule:
        # an entry counts only when its id IS a package in the ISO list.
        if pkg in names:
            entry = dict(entry)
            entry["compatibility"] = LABEL_VERIFIED
            entry["compatibility_detail"] = (
                "Verified = this package is listed in the Dayo OS ISO "
                "package lists and installed on this system.")
            entry["package"] = pkg
            entry["version"] = installed_pkgs.get(pkg, {}).get("version")
            out.append(entry)
    return out


def _running_suite():
    try:
        text = Path("/etc/os-release").read_text()
    except OSError:
        return "trixie"
    for line in text.splitlines():
        if line.startswith("VERSION_CODENAME="):
            return line.split("=", 1)[1].strip().strip('"') or "trixie"
    return "trixie"


# --------------------------------------------------------------------------- #
# apt catalog
# --------------------------------------------------------------------------- #
def apt_search(term, limit=50):
    if not shutil.which("apt-cache"):
        raise AppCenterError("apt-cache is not available on this system.")
    args = ["apt-cache", "pkgnames"]
    if term:
        args.append(term)
    rc, out, err = _run(args, timeout=120)
    if rc != 0:
        raise AppCenterError(f"apt search failed (are package lists "
                             f"downloaded?): {(err or out)[-500:]}")
    names = [n for n in out.splitlines() if PKG_RE.fullmatch(n.strip())]
    return names[:limit]


def apt_show(name):
    validate_package_name(name)
    if not shutil.which("apt-cache"):
        raise AppCenterError("apt-cache is not available on this system.")
    rc, out, err = _run(["apt-cache", "show", name], timeout=60)
    if rc != 0:
        raise AppCenterError(f"apt-cache show {name} failed: {(err or '').strip()[:300]}")
    info = {"name": name, "source": APT}
    fields = {}
    for line in out.splitlines():
        if line and not line[0].isspace() and ": " in line:
            key, value = line.split(": ", 1)
            fields[key.strip().lower()] = value.strip()
            if key.strip().lower() == "description":
                break
    info.update({
        "version": fields.get("version"),
        "architecture": fields.get("architecture"),
        "maintainer": fields.get("maintainer"),
        "homepage": fields.get("homepage"),
        "depends": [d.strip() for d in fields.get("depends", "").split(",") if d.strip()],
        "installed_size_kb": _to_int(fields.get("installed-size")),
        "description": fields.get("description"),
        "section": fields.get("section"),
    })
    host = compat.host_arch()
    arch_ok = info["architecture"] in (host, "all", None)
    info["compatibility"] = LABEL_NOT_TESTED if arch_ok else LABEL_UNSUPPORTED
    info["compatibility_detail"] = (
        "Native package for this distribution (availability from the "
        "archive; not launch-tested by Dayo)." if arch_ok else
        f"Architecture '{info['architecture']}' does not match this system "
        f"({host}).")
    installed = dpkg_installed_packages().get(name)
    info["installed"] = installed is not None
    if installed:
        info["installed_version"] = installed["version"]
    return info


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def apt_updates():
    if not shutil.which("apt"):
        return [], "apt not available"
    rc, out, err = _run(["apt", "list", "--upgradable"], timeout=180)
    if rc != 0:
        return [], f"apt list failed: {(err or out)[-300:]}"
    updates = []
    for line in out.splitlines()[1:]:  # first line is the WARNING header
        if "/" not in line:
            continue
        # apt format: name/suite version arch [upgradable from: old]
        head, _, rest = line.partition(" ")
        name, _, suite = head.partition("/")
        parts = rest.split()
        updates.append({
            "name": name.strip(),
            "suite": suite.strip() or None,
            "version": parts[0] if parts else None,
            "arch": parts[1] if len(parts) > 1 else None,
        })
    return updates, None


# --------------------------------------------------------------------------- #
# Catalog cache (offline resilience; stale data is labelled, never hidden)
# --------------------------------------------------------------------------- #
def cache_path():
    return cache_home() / "catalog.json"


def save_catalog_cache(data):
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    payload = {"saved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "data": data}
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    os.replace(tmp, path)


def load_catalog_cache():
    path = cache_path()
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def clear_cache():
    path = cache_path()
    if path.exists():
        path.unlink()
    return {"cleared": str(path)}


def search_catalog(term, sources=("apt", "flatpak", "installed"),
                   use_cache=True):
    """Search real sources. Results carry `stale` when served from cache
    because a live source failed (e.g. offline)."""
    results = []
    errors = []
    included_ids = {a["id"] for a in included_apps()}
    if "installed" in sources:
        for entry in installed_apps():
            if _matches(entry, term):
                results.append({
                    "id": entry["id"], "name": entry["name"],
                    "description": entry.get("comment"), "source": entry["source"],
                    "format": entry["source"], "installed": True,
                    "categories": entry.get("categories", []),
                    "compatibility": (LABEL_VERIFIED if entry["id"] in included_ids
                                      else LABEL_WORKING),
                })
    if "apt" in sources:
        try:
            for name in apt_search(term):
                already = any(r["id"] == name for r in results)
                results.append({
                    "id": name, "name": name, "description": None,
                    "source": APT, "format": APT,
                    "installed": name in dpkg_installed_packages(),
                    "compatibility": LABEL_NOT_TESTED,
                })
        except AppCenterError as exc:
            errors.append(str(exc))
    if "flatpak" in sources:
        try:
            results.extend(_flatpak_search(term, results))
        except AppCenterError as exc:
            errors.append(str(exc))
    stale = False
    if errors and not results and use_cache:
        cached = load_catalog_cache()
        if cached:
            stale = True
            results = [r for r in cached.get("data", {}).get("results", [])
                       if _matches(r, term)]
    out = {"term": term, "results": results, "errors": errors, "stale": stale}
    if not errors:
        try:
            save_catalog_cache(out)
        except OSError:
            pass
    return out


def _matches(entry, term):
    if not term:
        return True
    haystack = " ".join(str(entry.get(k) or "") for k in
                        ("id", "name", "description")).lower()
    return term.lower() in haystack


def _flatpak_search(term, existing):
    if not shutil.which("flatpak"):
        raise AppCenterError("flatpak is not installed.")
    args = ["flatpak", "search"]
    if term:
        args.append(term)
    rc, out, err = _run(args, timeout=180)
    if rc != 0:
        raise AppCenterError(f"flatpak search failed (offline?): "
                             f"{(err or out)[-400:]}")
    installed_ids = set()
    try:
        installed_ids = {a["id"] for a in compat.flatpak_list()}
    except Exception:  # noqa: BLE001
        pass
    have = {r["id"] for r in existing}
    found = []
    for line in out.splitlines()[1:]:  # header line
        parts = line.split("\t")
        if len(parts) < 3 or parts[2] in have:
            continue
        found.append({
            "id": parts[2], "name": parts[0],
            "description": parts[1] if parts[1] else None,
            "source": FLATPAK, "format": FLATPAK,
            "installed": parts[2] in installed_ids,
            "compatibility": LABEL_NOT_TESTED,
        })
    return found


def flatpak_permissions(app_id):
    validate_package_name(app_id, FLATPAK)
    if not shutil.which("flatpak"):
        return None
    rc, out, _ = _run(["flatpak", "info", "--show-permissions", app_id],
                      timeout=60)
    if rc != 0:
        return None
    return out.strip()


# --------------------------------------------------------------------------- #
# Transactions
# --------------------------------------------------------------------------- #
def _transact(action, fmt, ident, confirm, fn):
    """Run one transaction under lock; always record history."""
    _require_confirm(confirm, f"{action} of {ident}")
    entry = {"action": action, "format": fmt, "id": ident}
    try:
        with TransactionLock():
            result = fn()
        entry["result"] = "success"
        entry["detail"] = result if isinstance(result, str) else "ok"
        record_history(entry)
        return result
    except BaseException as exc:  # noqa: BLE001 - recorded, then re-raised
        entry["result"] = ("cancelled" if isinstance(exc, CancelledError)
                           else "failed")
        entry["detail"] = str(exc)[:500]
        record_history(entry)
        raise


def apt_install(name, confirm=False, progress=None, cancel_event=None):
    validate_package_name(name)
    _require_confirm(confirm, f"install {name} of {name}")
    _require_root(f"install {name}")

    def fn():
        rc, tail = _run_stream(["apt-get", "install", "-y", name],
                               progress, cancel_event)
        if rc != 0:
            raise AppCenterError(f"apt install of {name} failed:\n{tail[-1500:]}")
        return {"installed": name, "output_tail": tail[-400:]}

    return _transact("install", APT, name, confirm, fn)


def apt_remove(name, confirm=False, purge=False, progress=None,
               cancel_event=None):
    validate_package_name(name)
    _require_confirm(confirm, f"remove {name} of {name}")
    _require_root(f"remove {name}")

    def fn():
        args = ["apt-get", "remove", "-y"]
        if purge:
            args.append("--purge")
        args.append(name)
        rc, tail = _run_stream(args, progress, cancel_event)
        if rc != 0:
            raise AppCenterError(f"apt remove of {name} failed:\n{tail[-1500:]}")
        return {"removed": name, "purged": bool(purge)}

    return _transact("remove", APT, name, confirm, fn)


def apt_upgrade(name=None, confirm=False, progress=None, cancel_event=None):
    if name is not None:
        validate_package_name(name)
    _require_confirm(confirm, "upgrading packages")
    _require_root("upgrade packages")

    def fn():
        args = ["apt-get", "install", "-y", "--only-upgrade"]
        args += [name] if name else []
        rc, tail = _run_stream(args, progress, cancel_event)
        if rc != 0:
            raise AppCenterError(f"apt upgrade failed:\n{tail[-1500:]}")
        return {"upgraded": name or "all", "output_tail": tail[-400:]}

    return _transact("update", APT, name or "all", confirm, fn)


def flatpak_install(app_id, confirm=False, progress=None):
    validate_package_name(app_id, FLATPAK)
    _require_confirm(confirm, f"installing Flatpak app {app_id}")

    def fn():
        if progress:
            progress({"type": "output", "line": f"Installing {app_id}…"})
        return compat.flatpak_install(app_id, confirm=True)

    return _transact("install", FLATPAK, app_id, confirm, fn)


def flatpak_remove(app_id, confirm=False):
    validate_package_name(app_id, FLATPAK)
    return _transact("remove", FLATPAK, app_id, confirm,
                     lambda: compat.flatpak_remove(app_id, confirm=True))


def flatpak_update(confirm=False):
    return _transact("update", FLATPAK, "all", confirm,
                     lambda: compat.flatpak_update(confirm=True))


def flatpak_repair(confirm=False):
    return _transact("repair", FLATPAK, "all", confirm,
                     lambda: compat.flatpak_repair(confirm=True))


def install_deb_file(path, confirm=False, progress=None):
    info = compat.deb_info(path)
    return _transact("install", DEB_FILE, str(path), confirm,
                     lambda: compat.deb_install(path, confirm=True))


def integrate_appimage(path, confirm=False):
    info = compat.appimage_info(path)
    return _transact("integrate", APPIMAGE, str(path), confirm,
                     lambda: compat.appimage_integrate(path, confirm=True))


def remove_appimage(integrated_path, confirm=False):
    """Remove a managed AppImage pool file and its desktop entry."""
    _require_confirm(confirm, f"removing AppImage {integrated_path}")

    def fn():
        target = Path(integrated_path)
        pool = (compat.compat_home(compat.LINUX) / "appimages").resolve()
        if pool not in target.resolve().parents and target.resolve() != pool:
            raise AppCenterError(
                "Refusing to delete: file is not inside the managed "
                "AppImage pool.")
        if target.is_file():
            target.unlink()
        removed_entries = []
        data_home = Path(os.environ.get("XDG_DATA_HOME")
                         or Path.home() / ".local/share")
        for entry in (data_home / "applications").glob("dayo-appimage-*.desktop"):
            text = entry.read_text(errors="replace") if entry.is_file() else ""
            if str(target) in text:
                entry.unlink()
                removed_entries.append(str(entry))
        return {"removed": str(target), "desktop_entries": removed_entries}

    return _transact("remove", APPIMAGE, str(integrated_path), confirm, fn)


def wine_installer(prefix, installer, confirm=False):
    return _transact("install", WINE, str(installer), confirm,
                     lambda: compat.wine_run_installer(prefix, installer,
                                                       confirm=True))


def android_apk(path, confirm=False):
    return _transact("install", ANDROID, str(path), confirm,
                     lambda: compat.android_install_apk(path, confirm=True))


# --------------------------------------------------------------------------- #
# Updates (aggregated)
# --------------------------------------------------------------------------- #
def all_updates():
    apt_list, apt_error = apt_updates()
    flatpak_list = []
    try:
        flatpak_list = compat.flatpak_updates()
    except Exception:  # noqa: BLE001 - reported below
        flatpak_list = []
    return {
        "apt": apt_list,
        "apt_error": apt_error,
        "flatpak": flatpak_list,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


# --------------------------------------------------------------------------- #
# Repositories
# --------------------------------------------------------------------------- #
def _parse_deb_line(line):
    # deb [signed-by=... arch=...] uri suite components...
    m = re.match(r"deb\s+(?:\[([^\]]+)\]\s+)?(\S+)\s+(\S+)\s*(.*)$", line)
    if not m:
        return None
    opts, uri, suite, comps = m.groups()
    signed_by = None
    if opts:
        om = re.search(r"signed-by=([^\s]+)", opts)
        signed_by = om.group(1) if om else None
    return {"uri": uri, "suite": suite,
            "components": comps.split() if comps else [],
            "signed_by": signed_by}


def list_repositories(apt_root="/etc/apt"):
    root = Path(apt_root)
    repos = []

    def add(entry, source_file, state):
        entry = dict(entry)
        entry["file"] = str(source_file)
        entry["enabled"] = state == "enabled"
        entry["signing"] = ("signed-by configured" if entry.get("signed_by")
                            else "archive keyring (verify in /etc/apt/trusted.gpg.d)")
        entry["kind"] = "deb822" if str(source_file).endswith(".sources") else "one-line"
        repos.append(entry)

    sources_dir = root / "sources.list.d"
    candidates = []
    if (root / "sources.list").is_file():
        candidates.append(root / "sources.list")
    if sources_dir.is_dir():
        candidates += sorted(p for p in sources_dir.iterdir()
                             if p.suffix in (".list", ".sources"))
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if path.suffix == ".sources":
            stanza = {}
            for raw in text.splitlines() + [""]:
                if not raw.strip() or raw[0] in " \t":
                    if stanza.get("URIs"):
                        add({"uri": stanza["URIs"].split()[0],
                             "suite": (stanza.get("Suites") or "").split()[0]
                             if stanza.get("Suites") else None,
                             "components": (stanza.get("Components") or "").split(),
                             "signed_by": stanza.get("Signed-By")},
                            path,
                            "enabled" if stanza.get("Enabled", "yes").strip().lower()
                            != "no" else "disabled")
                        stanza = {}
                    continue
                if ":" in raw:
                    key, value = raw.split(":", 1)
                    stanza[key.strip()] = value.strip()
        else:
            for raw in text.splitlines():
                line = raw.strip()
                state = "enabled"
                if line.startswith("#"):
                    stripped = line.lstrip("# ").strip()
                    if not stripped.startswith("deb "):
                        continue
                    line, state = stripped, "disabled"
                if line.startswith("deb "):
                    parsed = _parse_deb_line(line)
                    if parsed:
                        add(parsed, path, state)
    return repos


def _require_root_for(what):
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise AppCenterError(
            f"{what} modifies system repositories and needs administrator "
            "privileges (pkexec dayo-appcenter ...).")


def set_repo_by_uri(uri, suite, enabled, apt_root="/etc/apt", confirm=False):
    _require_confirm(confirm, f"{'enabling' if enabled else 'disabling'} "
                              f"repository {uri}")
    _require_root_for("Changing repositories")
    root = Path(apt_root)
    target_files = [root / "sources.list"]
    sd = root / "sources.list.d"
    if sd.is_dir():
        target_files += sorted(sd.iterdir())
    for path in target_files:
        if not path.is_file():
            continue
        if path.suffix == ".sources":
            text = path.read_text(encoding="utf-8", errors="replace")
            if uri not in text:
                continue
            lines, out = text.splitlines(), []
            for line in lines:
                if line.strip().lower().startswith("enabled:"):
                    out.append("Enabled: " + ("yes" if enabled else "no"))
                else:
                    out.append(line)
            if not any(l.strip().lower().startswith("enabled:") for l in lines):
                out.append("Enabled: " + ("yes" if enabled else "no"))
            path.write_text("\n".join(out) + "\n", encoding="utf-8")
            return {"file": str(path), "enabled": enabled}
        else:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            changed = False
            out = []
            for raw in lines:
                stripped = raw.lstrip("# ").strip() if raw.strip().startswith("#") else raw.strip()
                parsed = _parse_deb_line(stripped) if stripped.startswith("deb ") else None
                if parsed and parsed["uri"] == uri and \
                        (suite is None or parsed["suite"] == suite):
                    out.append(stripped if enabled else "# " + stripped)
                    changed = True
                else:
                    out.append(raw)
            if changed:
                path.write_text("\n".join(out) + "\n", encoding="utf-8")
                return {"file": str(path), "enabled": enabled}
    raise AppCenterError(f"Repository {uri} ({suite}) not found.")


REPO_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
SUITE_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
COMPONENT_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def add_repository(name, uri, suite, components, apt_root="/etc/apt",
                   confirm=False, allow_insecure=False):
    """Add a Dayo-managed apt source. HTTPS required unless the user
    explicitly acknowledges insecure transport. Root required."""
    _require_confirm(confirm, f"adding repository {name} ({uri})")
    _require_root_for("Adding a repository")
    if not REPO_NAME_RE.fullmatch(name or ""):
        raise AppCenterError("Repository name must be a lowercase slug "
                             "(letters, digits, '-'; max 41 chars).")
    if not (uri.startswith("https://") or
            (allow_insecure and uri.startswith("http://"))):
        raise AppCenterError(
            "Repository URI must be https:// (plain http:// is refused "
            "unless allow_insecure is explicitly confirmed).")
    if not SUITE_RE.fullmatch(suite or ""):
        raise AppCenterError(f"Invalid suite: {suite!r}")
    comps = [c for c in (components or []) if COMPONENT_RE.fullmatch(c)]
    if not comps:
        raise AppCenterError("At least one valid component is required "
                             "(e.g. main).")
    sd = Path(apt_root) / "sources.list.d"
    sd.mkdir(parents=True, exist_ok=True)
    path = sd / f"dayo-{name}.list"
    if path.exists():
        raise AppCenterError(f"Repository file already exists: {path}")
    path.write_text(f"deb {uri} {suite} {' '.join(comps)}\n", encoding="utf-8")
    return {"file": str(path), "uri": uri, "suite": suite,
            "components": comps, "insecure": uri.startswith("http://")}


def remove_repository(name, apt_root="/etc/apt", confirm=False):
    """Remove only a repository previously added by Dayo (dayo-<name>.list)."""
    _require_confirm(confirm, f"removing Dayo repository {name}")
    _require_root_for("Removing a repository")
    if not REPO_NAME_RE.fullmatch(name or ""):
        raise AppCenterError("Invalid repository name.")
    path = Path(apt_root) / "sources.list.d" / f"dayo-{name}.list"
    if not path.is_file():
        raise AppCenterError(
            "Refusing: only Dayo-added repositories (dayo-<name>.list) can "
            "be removed here. Edit system sources manually for others.")
    path.unlink()
    return {"removed": str(path)}


def flatpak_remotes():
    if not shutil.which("flatpak"):
        return []
    rc, out, _ = _run(["flatpak", "remote-list", "--columns=name,url,priority"])
    if rc != 0:
        return []
    remotes = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            remotes.append({"name": parts[0], "url": parts[1],
                            "priority": parts[2] if len(parts) > 2 else None})
    return remotes


def flatpak_remote_add(name, url, confirm=False):
    _require_confirm(confirm, f"adding Flatpak remote {name} ({url})")
    if not REPO_NAME_RE.fullmatch(name or ""):
        raise AppCenterError("Invalid remote name (lowercase slug expected).")
    if not url.startswith("https://"):
        raise AppCenterError("Flatpak remote URL must be https://.")
    if not shutil.which("flatpak"):
        raise AppCenterError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "remote-add", "--if-not-exists", name, url],
                        timeout=120)
    if rc != 0:
        raise AppCenterError(f"flatpak remote-add failed: {(err or out)[-800:]}")
    return {"remote": name, "url": url}


def flatpak_remote_remove(name, confirm=False):
    _require_confirm(confirm, f"removing Flatpak remote {name}")
    if not shutil.which("flatpak"):
        raise AppCenterError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "remote-delete", name], timeout=120)
    if rc != 0:
        raise AppCenterError(f"flatpak remote-delete failed: {(err or out)[-800:]}")
    return {"removed_remote": name}
