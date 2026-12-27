"""Container management (Phase 29 §6).

Podman-first (rootless where the host allows), Docker
as detected fallback. Specs persist as documented
`dayo-container` v1 JSON under the data home and are
exportable. Safety gates: secret-shaped env keys need
their own confirmation, host volume binds are confined
to the user's home (project dirs included), host
networking and published ports are exposure-gated.
All operations are structured argv to the real runtime.
"""

import json
import os
import re
from pathlib import Path

from . import audit, config as _cfg, proc as _proc

_NAME_RE = re.compile(
    r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")
_SECRET_KEY_RE = re.compile(
    r"(password|passwd|secret|token|api[-_]?key|"
    r"private[-_]?key|credential)", re.IGNORECASE)
NETWORK_MODES = ("default", "none", "host", "bridge")


class ContainerError(Exception):
    pass


def detect_runtime(which_fn=_proc.which,
                   preference=None):
    pref = preference or _cfg.load_state().get(
        "container_runtime", "auto")
    podman = which_fn("podman")
    docker = which_fn("docker")
    if pref == "podman":
        rt = "podman" if podman else None
    elif pref == "docker":
        rt = "docker" if docker else None
    else:
        rt = "podman" if podman else (
            "docker" if docker else None)
    return {"runtime": rt, "podman": podman,
            "docker": docker,
            "rootless_preferred": True,
            "detail": ("podman (preferred, rootless)"
                       if rt == "podman" else
                       "docker" if rt == "docker" else
                       "no container runtime installed "
                       "(App Center: podman)")}


def _runtime_bin(runtime=None, which_fn=_proc.which):
    if runtime and runtime != "auto":
        rt = runtime
    else:
        rt = detect_runtime(which_fn)["runtime"]
    if not rt:
        raise ContainerError(
            "no container runtime (install podman via "
            "App Center)")
    binary = which_fn(rt)
    if binary is None:
        raise ContainerError(f"{rt} binary not found")
    return rt, binary


def _runtime_bin_for(runner=None):
    """Real binary when present; bare name when a fake
    runner is injected (tests / dry capability probes)."""
    try:
        return _runtime_bin()
    except ContainerError:
        if runner is not None:
            return "podman", "podman"
        raise


def _run(runtime_args, runner=None, timeout=300):
    rt, binary = _runtime_bin_for(runner)
    argv = [binary, *runtime_args]
    try:
        return rt, _proc.run(argv, timeout=timeout,
                             runner=runner)
    except _proc.ProcError as exc:
        raise ContainerError(str(exc)) from exc


def validate_spec(spec):
    name = str(spec.get("name") or "").strip()
    if not _NAME_RE.match(name):
        raise ContainerError(f"invalid container name "
                             f"{name!r}")
    if not spec.get("image"):
        raise ContainerError("image is required")
    env = spec.get("env") or {}
    if not isinstance(env, dict):
        raise ContainerError("env must be an object")
    for key in spec.get("volumes") or []:
        host = str(key.get("host") or "")
        if not host or not key.get("container"):
            raise ContainerError(
                "each volume needs host + container")
        resolved = Path(host).expanduser().resolve()
        home = Path.home().resolve()
        if resolved != home and home not in resolved.parents:
            raise ContainerError(
                f"volume host path {host!r} is outside "
                f"your home directory — refused "
                f"(binds are confined to home/projects)")
    net = spec.get("network", "default")
    if net not in NETWORK_MODES and \
            not _NAME_RE.match(str(net)):
        raise ContainerError(
            f"invalid network {net!r}")
    return spec


def secret_env_keys(spec):
    return [k for k in (spec.get("env") or {})
            if _SECRET_KEY_RE.search(str(k))]


def build_run_argv(binary, spec, detached=True):
    """Pure argv builder (testable, shown in the GUI)."""
    argv = [binary, "run"]
    if detached:
        argv.append("-d")
    argv += ["--name", spec["name"]]
    net = spec.get("network", "default")
    if net == "none":
        argv += ["--network", "none"]
    elif net == "host":
        argv += ["--network", "host"]
    elif net not in ("default", "bridge", None):
        argv += ["--network", str(net)]
    for key, value in (spec.get("env") or {}).items():
        argv += ["-e", f"{key}={value}"]
    for vol in spec.get("volumes") or []:
        host = str(Path(vol["host"]).expanduser())
        spec_str = f"{host}:{vol['container']}"
        if vol.get("readonly"):
            spec_str += ":ro"
        argv += ["-v", spec_str]
    for pub in spec.get("publish") or []:
        argv += ["-p", f"{pub['host_port']}:"
                       f"{pub['container_port']}"]
    if spec.get("memory"):
        argv += ["--memory", str(spec["memory"])]
    if spec.get("cpus"):
        argv += ["--cpus", str(spec["cpus"])]
    if spec.get("user"):
        argv += ["--user", str(spec["user"])]
    if spec.get("workdir"):
        argv += ["--workdir", str(spec["workdir"])]
    argv.append(spec["image"])
    argv += [str(c) for c in (spec.get("command") or [])]
    return argv


def _spec_path(name):
    return _cfg.containers_dir() / f"{name}.json"


def save_spec(spec):
    validate_spec(spec)
    spec = dict(spec)
    spec["format"] = _cfg.CONTAINER_SPEC_FORMAT
    spec["format_version"] = \
        _cfg.CONTAINER_SPEC_VERSION
    path = _spec_path(spec["name"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec, indent=2) + "\n")
    return {"saved": str(path)}


def load_spec(name):
    path = _spec_path(name)
    if not path.is_file():
        raise ContainerError(f"unknown container "
                             f"definition: {name}")
    return json.loads(path.read_text())


def list_specs():
    base = _cfg.containers_dir()
    out = []
    if base.is_dir():
        for entry in sorted(base.glob("*.json")):
            try:
                spec = json.loads(entry.read_text())
            except (OSError, ValueError):
                continue
            out.append({"name": spec.get("name",
                                         entry.stem),
                        "image": spec.get("image"),
                        "network": spec.get(
                            "network", "default")})
    return {"specs": out, "count": len(out)}


def create_container(spec, start=True, runner=None,
                     confirm_secrets=False,
                     confirm_exposed=False):
    validate_spec(spec)
    secrets = secret_env_keys(spec)
    if secrets and not confirm_secrets:
        raise ContainerError(
            f"environment contains secret-shaped keys "
            f"{secrets} — confirm explicitly (they are "
            f"stored in the plain spec file; prefer "
            f"secret files) ")
    if (spec.get("network") == "host"
            or spec.get("publish")) \
            and not confirm_exposed:
        raise ContainerError(
            "host networking / published ports expose "
            "services outside the container — explicit "
            "confirmation required")
    rt, binary = _runtime_bin_for(runner)
    verb = "run" if start else "create"
    argv = build_run_argv(binary, spec,
                          detached=True)
    if not start:
        argv[1] = "create"
        argv.remove("-d")
    try:
        rc, out, err = _proc.run(argv, timeout=600,
                                 runner=runner)
    except _proc.ProcError as exc:
        raise ContainerError(str(exc)) from exc
    if rc != 0:
        raise ContainerError(
            f"{rt} {verb} failed: "
            f"{(err or out).strip()[:400]}")
    save_spec(spec)
    audit.record("container.create", spec["name"],
                 runtime=rt, image=spec["image"],
                 started=bool(start))
    return {"created": spec["name"], "runtime": rt,
            "started": bool(start),
            "output": (out or "").strip()[:300]}


def _simple(verb_args, name, audit_event, runner=None,
            timeout=180):
    rt, (rc, out, err) = _run(
        [*verb_args, name], runner=runner,
        timeout=timeout)
    if rc != 0:
        raise ContainerError(
            f"{verb_args[0]} failed for {name}: "
            f"{(err or out).strip()[:400]}")
    audit.record(audit_event, name, runtime=rt)
    return {"ok": True, "name": name,
            "output": (out or "").strip()[:300]}


def start_container(name, runner=None):
    return _simple(["start"], name,
                   "container.start", runner)


def stop_container(name, runner=None):
    return _simple(["stop"], name,
                   "container.stop", runner)


def restart_container(name, runner=None):
    return _simple(["restart"], name,
                   "container.restart", runner)


def remove_container(name, confirm=False,
                     force=False, runner=None):
    if not confirm:
        raise ContainerError(
            "removing a container requires explicit "
            "confirmation")
    args = ["rm"]
    if force:
        args.append("-f")
    result = _simple(args, name, "container.remove",
                     runner) 
    spec_path = _spec_path(name)
    if spec_path.is_file():
        spec_path.unlink()
    return {**result, "removed": name,
            "spec_removed": True}


def container_logs(name, tail=200, runner=None):
    rt, (rc, out, err) = _run(
        ["logs", "--tail", str(int(tail)), name],
        runner=runner)
    if rc != 0:
        raise ContainerError(
            f"logs failed: {(err or out)[:300]}")
    return {"name": name, "runtime": rt,
            "logs": (out + err)[-20000:]}


def container_top(name, runner=None):
    rt, (rc, out, err) = _run(["top", name],
                              runner=runner)
    if rc != 0:
        raise ContainerError(
            f"top failed: {(err or out)[:300]}")
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return {"name": name, "runtime": rt,
            "processes": lines[:50]}


def parse_ps_json(text):
    """Parse `podman ps --format json` / docker lines."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return data
    except ValueError:
        pass
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def normalize_ps(rows):
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        names = row.get("Names") or row.get("names") \
            or []
        if isinstance(names, str):
            names = [names]
        out.append({
            "name": (names[0].lstrip("/")
                     if names else row.get("Id", "")
                     [:12]),
            "image": row.get("Image", ""),
            "state": row.get("State", ""),
            "status": row.get("Status", ""),
            "ports": row.get("Ports", ""),
        })
    return out


def list_containers(runner=None):
    rt, (rc, out, err) = _run(
        ["ps", "-a", "--format", "json"],
        runner=runner)
    if rc != 0:
        # older runtimes: fall back to plain ps
        rt, (rc, out, err) = _run(
            ["ps", "-a"], runner=runner)
        if rc != 0:
            raise ContainerError(
                f"ps failed: {(err or out)[:300]}")
        lines = [ln for ln in out.splitlines()
                 if ln.strip()]
        return {"runtime": rt, "containers": [],
                "raw": lines[:100],
                "detail": "table output (no JSON ps)"}
    return {"runtime": rt,
            "containers": normalize_ps(
                parse_ps_json(out))}


def inspect_container(name, runner=None):
    rt, (rc, out, err) = _run(["inspect", name],
                              runner=runner)
    if rc != 0:
        raise ContainerError(
            f"inspect failed: {(err or out)[:300]}")
    try:
        data = json.loads(out)
    except ValueError as exc:
        raise ContainerError(
            f"inspect output not JSON: {exc}") from exc
    entry = data[0] if isinstance(data, list) and data \
        else data
    return {"name": name, "runtime": rt,
            "inspect": entry}


def _find_rootless(obj, depth=0):
    if depth > 6:
        return None
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() == "rootless" \
                    and isinstance(value, bool):
                return value
            found = _find_rootless(value, depth + 1)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_rootless(item, depth + 1)
            if found is not None:
                return found
    return None


def runtime_info(runner=None):
    rt, (rc, out, err) = _run(["info", "--format",
                               "json"],
                              runner=runner)
    if rc != 0:
        rt, (rc, out, err) = _run(["info"],
                                  runner=runner)
        if rc != 0:
            raise ContainerError(
                f"info failed: {(err or out)[:300]}")
        return {"runtime": rt, "rootless": None,
                "raw": out[:2000],
                "detail": "text info output"}
    try:
        data = json.loads(out)
    except ValueError:
        return {"runtime": rt, "rootless": None,
                "raw": out[:2000]}
    rootless = _find_rootless(data)
    if rootless is None and rt == "podman":
        rootless = os.geteuid() != 0
    return {"runtime": rt, "rootless": rootless,
            "euid": os.geteuid(),
            "detail": "rootless" if rootless else
            "rootful (daemon/root mode)"}


def export_spec(name, out_path=None):
    spec = load_spec(name)
    text = json.dumps(spec, indent=2)
    if out_path:
        target = Path(out_path)
        target.parent.mkdir(parents=True,
                            exist_ok=True)
        target.write_text(text + "\n")
    return {"spec": spec,
            "written": str(out_path) if out_path
            else None,
            "warning": "exported spec may contain env "
                       "values — treat it as sensitive"
                       if spec.get("env") else None}


def import_spec(path, overwrite=False):
    src = Path(path)
    if not src.is_file():
        raise ContainerError(f"spec missing: {path}")
    try:
        spec = json.loads(src.read_text())
    except (OSError, ValueError) as exc:
        raise ContainerError(
            f"spec unreadable: {exc}") from exc
    validate_spec(spec)
    dest = _spec_path(spec["name"])
    if dest.is_file() and not overwrite:
        raise ContainerError(
            f"container definition already exists: "
            f"{spec['name']} (overwrite=False)")
    save_spec(spec)
    return {"imported": spec["name"],
            "path": str(dest)}
