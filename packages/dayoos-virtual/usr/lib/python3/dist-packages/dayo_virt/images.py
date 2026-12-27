"""Container image management (Phase 29 §7).

List/pull/inspect/history/remove/verify against the
real podman/docker runtime. Pulling records the digest
seen at pull time in our registry so `verify` can later
detect drift. Images are **never executed** just
because they were downloaded; inspections carry a
trust warning with whatever provenance labels exist.
"""

import json
import re
import time
from pathlib import Path

from . import audit, config as _cfg, containers as _ct
from . import proc as _proc


class ImageError(Exception):
    pass


def _registry_path(image_ref):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_",
                  image_ref)[:120]
    return _cfg.images_dir() / f"{safe}.json"


def _run(args, runner=None, timeout=1200):
    rt, binary = _ct._runtime_bin_for(runner)
    try:
        return rt, _proc.run([binary, *args],
                             timeout=timeout,
                             runner=runner)
    except _proc.ProcError as exc:
        raise ImageError(str(exc)) from exc


def normalize_image_row(row):
    if not isinstance(row, dict):
        return None
    names = row.get("RepoTags") or row.get("Names") \
        or []
    repo = row.get("Repository") or ""
    tag = row.get("Tag") or ""
    if repo and tag:
        ref = f"{repo}:{tag}"
    elif names:
        ref = names[0]
    else:
        ref = row.get("Id", "")[:12]
    return {
        "ref": ref,
        "id": str(row.get("Id", ""))[:19],
        "size": row.get("Size"),
        "created": row.get("Created"),
        "digest": (row.get("Digest")
                   or (row.get("RepoDigests") or [None])[0]),
        "labels": row.get("Labels") or {},
    }


def list_images(runner=None):
    rt, (rc, out, err) = _run(
        ["images", "--format", "json"], runner=runner,
        timeout=300)
    if rc != 0:
        raise ImageError(
            f"images failed: {(err or out)[:300]}")
    rows = _ct.parse_ps_json(out) if out.strip() \
        else []
    images = [normalize_image_row(r) for r in rows]
    return {"runtime": rt,
            "images": [i for i in images if i]}


def pull_image(ref, runner=None):
    text = str(ref or "").strip()
    if not text:
        raise ImageError("image reference required")
    rt, (rc, out, err) = _run(["pull", text],
                              runner=runner,
                              timeout=3600)
    if rc != 0:
        raise ImageError(
            f"pull failed: {(err or out)[:400]}")
    inspected = inspect_image(text, runner=runner)
    digest = (inspected.get("digests") or [None])[0]
    record = {"ref": text, "digest": digest,
              "runtime": rt,
              "pulled_at": time.strftime(
                  "%Y-%m-%dT%H:%M:%S%z",
                  time.gmtime())}
    path = _registry_path(text)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2)
                    + "\n")
    audit.record("image.pull", text, runtime=rt,
                 digest=digest)
    return {"pulled": text, "runtime": rt,
            "digest": digest,
            "note": "image downloaded only — nothing "
                    "was executed"}


def inspect_image(ref, runner=None):
    if not str(ref or "").strip():
        raise ImageError("image reference required")
    rt, (rc, out, err) = _run(["inspect", ref],
                              runner=runner,
                              timeout=300)
    if rc != 0:
        raise ImageError(
            f"inspect failed: {(err or out)[:300]}")
    try:
        data = json.loads(out)
    except ValueError as exc:
        raise ImageError(
            f"inspect output not JSON: {exc}") from exc
    entry = data[0] if isinstance(data, list) and data \
        else data
    digests = []
    for key in ("RepoDigests", "Digest"):
        value = entry.get(key)
        if isinstance(value, list):
            digests += [str(v) for v in value]
        elif value:
            digests.append(str(value))
    config = entry.get("Config") or {}
    labels = config.get("Labels") or {}
    provenance = {
        k: labels[k] for k in labels
        if k.startswith("org.opencontainers.image.")}
    rootfs = entry.get("RootFS") or {}
    layers = rootfs.get("Layers") or []
    history = entry.get("history") or []
    size = entry.get("Size")
    return {
        "ref": ref, "runtime": rt,
        "id": entry.get("Id"),
        "digests": digests,
        "size_bytes": size,
        "layer_count": len(layers) or len(history),
        "entrypoint": config.get("Entrypoint"),
        "cmd": config.get("Cmd"),
        "user": config.get("User"),
        "labels": labels,
        "provenance": provenance,
        "warning": "untrusted image unless its source "
                   "is verified — inspection ran no "
                   "code from it",
    }


def image_history(ref, runner=None):
    rt, (rc, out, err) = _run(
        ["history", "--format", "json", ref],
        runner=runner, timeout=300)
    if rc != 0:
        raise ImageError(
            f"history failed: {(err or out)[:300]}")
    rows = _ct.parse_ps_json(out) if out.strip() \
        else []
    layers = []
    for row in rows:
        if isinstance(row, dict):
            layers.append({
                "id": str(row.get("Id", ""))[:19],
                "size": row.get("Size"),
                "created": row.get("Created"),
                "created_by": str(
                    row.get("CreatedBy", ""))[:120],
            })
    return {"ref": ref, "runtime": rt,
            "layers": layers,
            "count": len(layers)}


def verify_image(ref, runner=None):
    record_path = _registry_path(ref)
    if not record_path.is_file():
        return {"ref": ref, "verified": False,
                "detail": "no pull record in the Dayo "
                          "registry — pull with Dayo "
                          "Container Manager first, or "
                          "verify the digest with your "
                          "registry"}
    record = json.loads(record_path.read_text())
    current = inspect_image(ref, runner=runner)
    digests = current.get("digests") or []
    recorded = record.get("digest")
    matched = recorded in digests if recorded else False
    return {"ref": ref, "verified": matched,
            "recorded_digest": recorded,
            "current_digests": digests,
            "pulled_at": record.get("pulled_at"),
            "detail": ("digest matches pull-time "
                       "record" if matched else
                       "DIGEST DRIFT: current image "
                       "differs from what Dayo "
                       "recorded at pull time")}


def remove_image(ref, confirm=False, runner=None):
    if not confirm:
        raise ImageError(
            "removing an image requires explicit "
            "confirmation")
    rt, (rc, out, err) = _run(["rmi", ref],
                              runner=runner,
                              timeout=600)
    if rc != 0:
        raise ImageError(
            f"rmi failed: {(err or out)[:300]}")
    record_path = _registry_path(ref)
    if record_path.is_file():
        record_path.unlink()
    audit.record("image.remove", ref, runtime=rt)
    return {"removed": ref, "runtime": rt,
            "output": (out or "").strip()[:300]}


def searched_registries():
    return {"detail": "Dayo Container Manager pulls "
                      "from the runtime's configured "
                      "registries (podman: "
                      "/etc/containers/registries.conf). "
                      "Use fully-qualified references "
                      "(docker.io/library/alpine:3) to "
                      "avoid ambiguity; short names "
                      "follow runtime policy. Tag "
                      "search requires a registry UI/API "
                      "and is not faked here."}
