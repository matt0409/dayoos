"""Lazy Phase 20 SDK delegation (Phase 28).

Every Studio operation that Phase 20 already implements
(templates, manifest validation, build/test/run,
packaging, permissions, doctor) is delegated to
`dayo_sdk` and labelled by source. The dev-tree
fallback lets the repo checkout work without install.
Unavailability is reported honestly, never simulated.
"""

import sys
from pathlib import Path


class SdkUnavailable(Exception):
    pass


def sdk_module(name):
    try:
        import importlib
        return importlib.import_module(f"dayo_sdk.{name}")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-sdk" / "usr" \
            / "lib" / "python3" / "dist-packages"
        if (cand / "dayo_sdk").is_dir():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    f"dayo_sdk.{name}")
            except Exception as exc:  # noqa: BLE001
                raise SdkUnavailable(
                    f"dayo_sdk.{name} import failed: "
                    f"{exc}") from exc
    raise SdkUnavailable(
        "dayo_sdk not importable (is dayoos-sdk "
        "installed?)")


def available():
    try:
        sdk_module("engine")
        return True
    except SdkUnavailable:
        return False


def list_templates():
    mod = sdk_module("templates")
    try:
        rows = mod.list_templates()
    except Exception as exc:  # noqa: BLE001
        raise SdkUnavailable(
            f"SDK template listing failed: {exc}") \
            from exc
    out = []
    for row in rows or []:
        if isinstance(row, dict):
            out.append({
                "id": row.get("id") or row.get("name"),
                "name": row.get("name")
                or row.get("id"),
                "description": row.get("description",
                                       ""),
                "source": "dayo-sdk",
            })
        elif isinstance(row, str):
            out.append({"id": row, "name": row,
                        "description": "",
                        "source": "dayo-sdk"})
    return out


def create_project(name, template_id, dest_parent,
                   app_id=None):
    mod = sdk_module("templates")
    return mod.create_project(
        name, template_id=template_id,
        dest_parent=str(dest_parent), app_id=app_id)


def validate_project(project_dir):
    mod = sdk_module("manifest")
    fn = getattr(mod, "validate_project", None)
    if fn is None:
        data = mod.load_dayofile(project_dir)
        result = mod.validate_dayofile(data)
        return {**result, "data": data}
    return fn(project_dir)


def load_manifest(project_dir):
    mod = sdk_module("manifest")
    return mod.load_dayofile(project_dir)


def validate_dayofile(data):
    mod = sdk_module("manifest")
    return mod.validate_dayofile(data)


def generate_desktop(data):
    mod = sdk_module("manifest")
    return mod.generate_desktop(data)


def generate_metainfo(data):
    mod = sdk_module("manifest")
    return mod.generate_metainfo(data)


def validate_permissions(permissions):
    mod = sdk_module("permissions")
    return mod.validate_permissions(permissions)


def flatpak_finish_args(permissions):
    mod = sdk_module("permissions")
    return mod.flatpak_finish_args(permissions)


def project_build(project_dir, runner=None):
    mod = sdk_module("project")
    return mod.build(project_dir, runner=runner)


def project_test(project_dir, runner=None):
    mod = sdk_module("project")
    return mod.test(project_dir, runner=runner)


def project_run(project_dir, runner=None):
    mod = sdk_module("project")
    return mod.run_project(project_dir, runner=runner)


def project_clean(project_dir):
    mod = sdk_module("project")
    return mod.clean(project_dir)


def build_deb(project_dir, out_dir=None, runner=None):
    mod = sdk_module("packaging")
    return mod.build_deb(project_dir, out_dir=out_dir,
                         runner=runner)


def build_flatpak_manifest(project_dir, out_path=None):
    mod = sdk_module("packaging")
    return mod.build_flatpak_manifest(
        project_dir, out_path=out_path)


def stage_appimage(project_dir, out_dir=None):
    mod = sdk_module("packaging")
    return mod.stage_appimage_metadata(
        project_dir, out_dir=out_dir)


def doctor():
    mod = sdk_module("doctor")
    return mod.run_doctor()


def check_tools():
    mod = sdk_module("doctor")
    return mod.check_tools()


def sdk_info():
    mod = sdk_module("engine")
    return mod.sdk_info()
