"""Dayo packaging (Phase 20, SDK §7).

- DEB: real builds via dpkg-deb (control generated from
  dayo.json; payload = entry point, icon, desktop entry,
  AppStream metainfo, docs). Install/remove via confirmed
  pkexec dpkg — never simulated.
- Flatpak: manifest JSON generation + permission mapping.
  Building needs flatpak-builder on the host; when absent
  the result says so instead of faking a bundle.
- AppImage: metadata staging only (appimagetool is a
  host tool; absent → honest NOT TESTED path).
- Integrity: SHA256SUMS sidecar for built artifacts.
  Signing keys are never stored by the SDK (see
  docs/DAYO_SDK_OVERVIEW.md supply-chain notes).
"""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from . import manifest as _manifest
from . import permissions as _perms


class PackageError(Exception):
    pass


def _runner(argv, timeout=600):
    try:
        proc = subprocess.run(argv, capture_output=True,
                              text=True, timeout=timeout)
        return proc.returncode, proc.stdout or "", \
            proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_sha256sums(artifact_paths, out_path):
    lines = []
    for artifact in artifact_paths:
        lines.append(f"{_sha256(artifact)}  "
                     f"{Path(artifact).name}")
    Path(out_path).write_text("\n".join(lines) + "\n")
    return {"path": str(out_path), "count": len(lines)}


_DEB_ARCH = {"x86_64": "amd64", "aarch64": "arm64",
             "any": "all"}


def _deb_arch(data):
    arches = data.get("architectures") or ["any"]
    return _DEB_ARCH.get(arches[0], "all")


def _deb_control(data):
    app_id = data["app_id"]
    package = data.get("deb_package") or \
        app_id.rsplit(".", 1)[-1].lower().replace("_", "-")
    lines = [
        f"Package: {package}",
        f"Version: {data.get('version', '1.0.0')}",
        "Section: utils",
        "Priority: optional",
        f"Architecture: {_deb_arch(data)}",
        f"Maintainer: {(data.get('developer') or {}).get('name', 'Dayo Developer')} <{(data.get('developer') or {}).get('email', 'dev@example.com')}>",
        "Depends: python3 (>= 3.11)",
    ]
    runtime = data.get("runtime") or {}
    if runtime.get("pyqt6"):
        lines[-1] += ", python3-pyqt6"
    lines.append(
        f"Description: {data.get('name', app_id)}\n "
        f"{data.get('summary', '')}")
    return "\n".join(lines) + "\n", package


def build_deb(project_dir, out_dir=None, runner=None):
    """Build a real .deb with dpkg-deb. Validation runs
    first; any validation error aborts the build."""
    run = runner or _runner
    project = Path(project_dir).expanduser().resolve()
    check = _manifest.validate_project(project)
    if not check["valid"]:
        raise PackageError(
            "validation failed: "
            + "; ".join(check["errors"][:5]))
    if not shutil.which("dpkg-deb"):
        raise PackageError(
            "dpkg-deb not found — install dpkg-dev "
            "(dayo doctor shows guidance)")
    data = check["data"]
    app_id = data["app_id"]
    control_text, package = _deb_control(data)
    version = str(data.get("version", "1.0.0"))
    out_dir = Path(out_dir).expanduser().resolve() if out_dir else project / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    stage = out_dir / f".stage-{package}-{version}"
    if stage.exists():
        shutil.rmtree(stage)
    try:
        bin_dir = stage / "usr" / "bin"
        share = stage / "usr" / "share"
        bin_dir.mkdir(parents=True)
        entry = project / data["entry_point"]
        target = bin_dir / Path(data["entry_point"]).name
        if entry.is_file():
            shutil.copy2(entry, target)
            target.chmod(target.stat().st_mode | 0o111)
        else:
            raise PackageError(
                f"entry point missing: {data['entry_point']}")
        icon_rel = data.get("icon", "")
        if icon_rel and (project / icon_rel).is_file():
            icons = share / "icons" / "hicolor" / \
                "scalable" / "apps"
            icons.mkdir(parents=True)
            icon_name = Path(icon_rel).stem
            shutil.copy2(project / icon_rel,
                         icons / f"{icon_name}.svg")
        apps = share / "applications"
        apps.mkdir(parents=True)
        (apps / f"{app_id}.desktop").write_text(
            check["desktop"])
        meta_dir = share / "metainfo"
        meta_dir.mkdir(parents=True)
        (meta_dir / f"{app_id}.metainfo.xml").write_text(
            check["metainfo"])
        doc_dir = share / "doc" / package
        doc_dir.mkdir(parents=True)
        readme = project / "README.md"
        if readme.is_file():
            shutil.copy2(readme, doc_dir / "README.md")
        debian_dir = stage / "DEBIAN"
        debian_dir.mkdir(parents=True)
        (debian_dir / "control").write_text(control_text)
        deb_name = f"{package}_{version}_all.deb"
        deb_path = out_dir / deb_name
        if deb_path.exists():
            deb_path.unlink()
        rc, out, err = run(
            ["dpkg-deb", "--build", str(stage),
             str(deb_path)])
        if rc != 0 or not deb_path.is_file():
            raise PackageError(
                f"dpkg-deb failed: {(err or out)[:300]}")
        sums = write_sha256sums(
            [deb_path], out_dir / "SHA256SUMS")
        return {"package": package, "path": str(deb_path),
                "sha256": _sha256(deb_path),
                "sha256sums": sums["path"],
                "bytes": deb_path.stat().st_size,
                "detail": f"built {deb_name} with dpkg-deb"}
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


def build_flatpak_manifest(project_dir, out_path=None):
    """Generate (never claim to build) a Flatpak manifest."""
    project = Path(project_dir)
    check = _manifest.validate_project(project)
    if not check["valid"]:
        raise PackageError(
            "validation failed: "
            + "; ".join(check["errors"][:5]))
    data = check["data"]
    finish = _perms.flatpak_finish_args(
        data.get("permissions", []))
    runtime = data.get("flatpak_runtime") or \
        {"id": "org.kde.Platform", "branch": "6.8"}
    manifest = {
        "app-id": data["app_id"],
        "runtime": runtime["id"],
        "runtime-version": runtime.get("branch", "6.8"),
        "sdk": runtime["id"],
        "command": Path(data["entry_point"]).name,
        "finish-args": finish,
        "modules": [{
            "name": "app",
            "buildsystem": "simple",
            "build-commands": [
                "install -Dm755 ENTRY_POINT "
                "/app/bin/ENTRY_POINT".replace(
                    "ENTRY_POINT",
                    Path(data["entry_point"]).name),
            ],
            "sources": [{"type": "dir", "path": "."}],
        }],
        "note": "Generated by Dayo SDK. Build with "
                "flatpak-builder on a host that has it; "
                "the SDK does not claim a built bundle.",
    }
    out = Path(out_path) if out_path else \
        project / "dist" / f"{data['app_id']}.flatpak.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2) + "\n")
    return {"path": str(out), "manifest": manifest,
            "builder_available": shutil.which(
                "flatpak-builder") is not None,
            "detail": "manifest generated; flatpak-builder "
                      "build NOT run by the SDK"}


def stage_appimage_metadata(project_dir, out_dir=None):
    """Stage AppDir metadata (desktop/icon/metainfo) for a
    future appimagetool run. Honest about the missing tool."""
    project = Path(project_dir)
    check = _manifest.validate_project(project)
    if not check["valid"]:
        raise PackageError(
            "validation failed: "
            + "; ".join(check["errors"][:5]))
    data = check["data"]
    app_id = data["app_id"]
    out_dir = Path(out_dir) if out_dir else \
        project / "dist" / "appdir"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{app_id}.desktop").write_text(
        check["desktop"])
    icon_rel = data.get("icon", "")
    staged_icon = None
    if icon_rel and (project / icon_rel).is_file():
        staged_icon = out_dir / f"{Path(icon_rel).stem}.svg"
        shutil.copy2(project / icon_rel, staged_icon)
    (out_dir / f"{app_id}.metainfo.xml").write_text(
        check["metainfo"])
    return {"appdir": str(out_dir),
            "appimagetool_available": shutil.which(
                "appimagetool") is not None,
            "detail": "AppDir metadata staged; run "
                      "appimagetool on a host that has it "
                      "to produce the AppImage (NOT TESTED "
                      "without the tool)"}


def install_deb(deb_path, *, confirm=False, runner=None):
    """Install via confirmed pkexec dpkg. Without
    confirmation this refuses (exit-3 semantics upstream)."""
    if not confirm:
        raise PackageError(
            "install requires explicit confirmation")
    run = runner or _runner
    if not Path(deb_path).is_file():
        raise PackageError(f"package not found: {deb_path}")
    rc, out, err = run(["pkexec", "dpkg", "-i",
                        str(deb_path)])
    return {"installed": rc == 0, "returncode": rc,
            "output": (out + err)[-500:]}


def remove_deb(package, *, confirm=False, runner=None):
    if not confirm:
        raise PackageError(
            "removal requires explicit confirmation")
    run = runner or _runner
    rc, out, err = run(["pkexec", "dpkg", "-r", package])
    return {"removed": rc == 0, "returncode": rc,
            "output": (out + err)[-500:]}
