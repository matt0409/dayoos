"""Virtualization engine façade (Phase 29).

One entry point for the GUI/CLI: capability report,
merged VM view (local definitions + libvirt domains
when reachable), guest registry, and read-only/
plan-only intents. Intents never start/stop/delete
anything and never create exposed networking — those
stay explicit, confirmed actions in the GUI/CLI.
"""

from . import (aiassist, audit, backup, caps, config as _cfg,
               containers, disks, guests, images, monitor,
               networks, sandbox, studioenv, vms)

ENGINE_NAME = "dayo-virtualization"
ENGINE_VERSION = "1.0.0"


class VirtError(Exception):
    pass


def capability_report(runner=None):
    state = _cfg.load_state()
    report = caps.full_report(
        runner=runner,
        virsh_uri=state.get("virsh_uri",
                            "qemu:///session"))
    audit.record("caps.report", "host",
                 vm_ready=report["vm_ready"],
                 kvm_ready=report["kvm_ready"])
    return report


def machines_overview(runner=None):
    local = vms.list_local()
    domains = []
    domain_error = None
    try:
        domains = vms.list_domains(runner=runner) \
            ["domains"]
    except Exception as exc:  # noqa: BLE001
        domain_error = str(exc)
    by_name = {d["name"]: d for d in domains}
    merged = []
    for machine in local["machines"]:
        live = by_name.get(machine["name"])
        merged.append({
            **machine,
            "live_state": live["state"]
            if live else "not running / not defined",
            "defined_in_libvirt": live is not None,
        })
    return {"machines": merged,
            "libvirt_domains": domains,
            "libvirt_error": domain_error,
            "note": "local definitions are Dayo-"
                    "stored; live state comes from "
                    "libvirt when reachable"}


def handle_intent(text, runner=None):
    low = (text or "").lower()
    if "capabilit" in low or "doctor" in low \
            or "supported" in low:
        return {"intent": "capabilities",
                "report": capability_report(
                    runner=runner),
                "executed": False}
    if "recommend" in low:
        guest_id = "other-linux"
        for gid in ("windows", "ubuntu", "debian",
                    "fedora", "dayoos", "bsd"):
            if gid in low:
                guest_id = gid
                break
        return {"intent": "recommend_resources",
                **aiassist.recommend_resources(
                    guest_id),
                "executed": False}
    if "guest" in low or "operating system" in low:
        return {"intent": "list_guests",
                **guests.list_guests(),
                "executed": False}
    if "machine" in low or "vm" in low:
        return {"intent": "list_machines",
                **machines_overview(runner=runner),
                "executed": False}
    if "container" in low:
        try:
            listing = containers.list_containers(
                runner=runner)
        except containers.ContainerError as exc:
            listing = {"detail": str(exc),
                       "containers": []}
        return {"intent": "list_containers",
                **listing, "executed": False}
    if "sandbox" in low:
        return {"intent": "sandbox_profiles",
                "profiles": sandbox.PROFILES,
                "engine": sandbox.available_engine(),
                "executed": False}
    if "explain" in low or "error" in low:
        return {"intent": "explain_error",
                **aiassist.explain_error(text),
                "executed": False}
    if "network" in low:
        return {"intent": "network_troubleshooting",
                **aiassist.network_troubleshooting(),
                "executed": False}
    return {"intent": "unknown", "executed": False,
            "detail": "supported (read-only/plan-"
                      "only): 'capabilities / "
                      "doctor', 'recommend "
                      "resources for <guest>', "
                      "'list guests', 'list "
                      "machines', 'list "
                      "containers', 'sandbox "
                      "profiles', 'explain error: "
                      "<output>', 'network help'"}
