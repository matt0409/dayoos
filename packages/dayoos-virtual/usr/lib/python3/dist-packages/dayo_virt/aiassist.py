"""AI assistance for virtualization (Phase 29 §13).

Local-first: pattern-based error explanation over real
tool output, resource recommendations from real host
capabilities, container-config text generation, network
troubleshooting checklists, and sandbox-permission
explanations. Optional LLM text delegates to Phase 17
only with explicit consent. AI output is reviewable
text — nothing privileged is executed because of it,
and VM images/container secrets are never uploaded by
Studio itself.
"""

import re
import sys
from pathlib import Path

from . import caps as _caps, containers as _ct
from . import sandbox as _sandbox

_ERROR_PATTERNS = [
    (r"failed to connect to the hypervisor|"
     r"Unable to open unix socket|Cannot.*libvirt",
     "Libvirt is unreachable (daemon not running or "
     "the user lacks permission).",
     "Start libvirt (System Settings → Services or "
     "`sudo systemctl start libvirtd`), or use the "
     "qemu:///session URI which needs no daemon. Do "
     "not run the GUI as root to work around this."),
    (r"failed to get domain|Domain not found",
     "The named VM is not defined in libvirt.",
     "Run `dayo-virt vm-list` to see defined domains; "
     "define it first (VMs tab → Create)."),
    (r"internal error.*process exited|"
     r"qemu-system.*not found|No such file.*qemu",
     "QEMU failed to start (binary or firmware "
     "missing, or bad path in the XML).",
     "Install qemu-system-x86 (App Center) and OVMF "
     "for UEFI guests, then retry."),
    (r"permission denied.*\/dev\/kvm|"
     r"Could not access KVM kernel module",
     "KVM acceleration is not permitted for this "
     "user.",
     "Add your user to the kvm group and log in "
     "again; without KVM the VM only emulates (slow) "
     "and Dayo says so."),
    (r"Guest pool|no space left|qemu-img.*failed",
     "Disk creation/operation failed — often "
     "insufficient free space.",
     "Free space in your home directory, or create a "
     "smaller disk; qemu-img output shows the exact "
     "reason."),
    (r"Address already in use|cannot assign requested "
     r"address",
     "A network resource (bridge/tap/port) is taken.",
     "Check for a leftover network or a published "
     "port (`dayo-virt net-list`, container ports)."),
    (r"podman|docker.*(denied|permission)|"
     r"cannot connect to.*docker",
     "The container runtime is unreachable or "
     "denies access.",
     "For Podman rootless: `podman info` should work "
     "after login. For Docker: the socket needs "
     "docker-group membership."),
    (r"image.*not found|manifest unknown|"
     r"repository.*does not exist",
     "The image reference does not resolve.",
     "Use a fully-qualified reference "
     "(docker.io/library/alpine:3) and check the tag "
     "spelling."),
    (r"bwrap|bubblewrap",
     "The sandbox launcher failed.",
     "Bubblewrap must be installed (App Center) and "
     "unprivileged user namespaces enabled; see "
     "`dayo-virt caps`."),
]


def explain_error(output):
    text = str(output or "")
    matched = []
    for pattern, explanation, suggestion in \
            _ERROR_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            matched.append({
                "explanation": explanation,
                "suggestion": suggestion})
    tail = [ln for ln in text.strip().splitlines()
            if ln.strip()][-3:]
    return {"matched": matched, "tail": tail,
            "note": "classification only — nothing "
                    "was executed or changed"}


def recommend_resources(guest_id="other-linux",
                        caps_report=None):
    from . import guests as _guests
    guest = _guests.get_guest(guest_id)
    if guest is None:
        raise ValueError(
            f"unknown guest {guest_id!r}")
    report = caps_report or _caps.full_report()
    host = report.get("host", {})
    cpus = host.get("cpus") or 0
    total = host.get("mem_total_mib") or 0
    rec_vcpus = guest["recommended_vcpus"]
    rec_ram = guest["recommended_ram_mib"]
    safe_vcpus = max(1, cpus - 1) if cpus else rec_vcpus
    safe_ram = int(total * 0.5) if total else rec_ram
    notes = []
    if rec_vcpus > safe_vcpus:
        notes.append(
            f"guest recommends {rec_vcpus} vCPUs but "
            f"leave 1 host core → at most {safe_vcpus} "
            f"is a safe host allocation")
    if rec_ram > safe_ram:
        notes.append(
            f"guest recommends {rec_ram} MiB but half "
            f"the host RAM is {safe_ram} MiB — the "
            f"host desktop needs the rest")
    if not report.get("kvm_ready"):
        notes.append("KVM is not ready on this host: "
                     "the VM will emulate (much "
                     "slower); fix caps reasons "
                     "first if possible")
    return {
        "guest": guest["id"],
        "recommended_vcpus": rec_vcpus,
        "recommended_ram_mib": rec_ram,
        "safe_vcpus_on_this_host": safe_vcpus,
        "safe_ram_mib_on_this_host": safe_ram,
        "host": host, "notes": notes,
        "suggested": {
            "vcpus": min(rec_vcpus, safe_vcpus),
            "memory_mib": min(rec_ram, safe_ram),
        },
    }


def generate_container_config(image, name,
                              env=None,
                              network="default"):
    spec = {"name": name, "image": image,
            "env": dict(env or {}),
            "network": network}
    _ct.validate_spec(spec)
    import json
    text = json.dumps(spec, indent=2)
    return {"spec": spec,
            "spec_json": text,
            "run_argv_preview": _ct.build_run_argv(
                "<podman>", spec),
            "note": "review, then create explicitly — "
                    "nothing was started"}


def network_troubleshooting(mode="nat"):
    lines = [
        "1. Confirm the VM/container is actually "
        "running (" + mode + " mode).",
    ]
    if mode == "nat":
        lines += [
            "2. NAT uses libvirt's default network: "
            "check `dayo-virt net-list` shows it "
            "active.",
            "3. The guest needs DHCP (default in "
            "most installers) on the virtio NIC.",
            "4. Publishing a port needs an explicit "
            "container -p / port-forward rule.",
        ]
    elif mode == "isolated":
        lines += [
            "2. Isolated networks have NO route to "
            "host or internet by design — that is "
            "the point of the mode.",
        ]
    elif mode == "bridged":
        lines += [
            "2. Bridged guests sit on your LAN: "
            "check the VM got a LAN address and the "
            "host bridge is up (`dayo-virt net-list` "
            "context via Network Center).",
        ]
    else:
        lines += [
            "2. Network mode is 'none': the guest "
            "has no interfaces by design.",
        ]
    lines.append(
        "Never expose a guest by bridging until "
        "you mean to — bridged guests are LAN "
        "citizens.")
    return {"checklist": lines, "mode": mode}


def explain_sandbox_profile(profile):
    if profile not in _sandbox.PROFILES:
        raise ValueError(f"unknown profile "
                         f"{profile!r}")
    cfg = _sandbox.PROFILES[profile]
    facts = [
        f"Profile: {profile} — {cfg['description']}",
        "Network: " + ("allowed" if cfg["network"]
                        else "blocked (unshared)"),
        "Home directory: " + {
            "hidden": "not visible inside the "
                      "sandbox",
            "project": "only the project folder is "
                       "bound",
            "tmpfs": "a throwaway home that vanishes "
                     "at exit",
        }.get(cfg["home"], cfg["home"]),
        "System directories: read-only.",
        "/tmp: disposable tmpfs.",
    ]
    return {"profile": profile, "facts": facts,
            "warning": "a sandbox reduces risk; it "
                       "does not guarantee complete "
                       "protection"}


def explain_with_ai(text, consent=False):
    if not consent:
        return {"available": False,
                "detail": "LLM explanation is opt-in: "
                          "pass consent=True (CLI "
                          "--ai-consent) after "
                          "reviewing what would be "
                          "sent. Local explanations "
                          "need no consent/network."}
    try:
        import importlib
        ai = importlib.import_module("dayo_ai.engine")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-ai" / "usr" \
            / "lib" / "python3" / "dist-packages"
        if (cand / "dayo_ai").is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                ai = importlib.import_module(
                    "dayo_ai.engine")
            except Exception as exc:  # noqa: BLE001
                return {"available": False,
                        "detail": f"dayo_ai import "
                                  f"failed: {exc}"}
        else:
            return {"available": False,
                    "detail": "dayo_ai not importable"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get(
            "providers", []) if p.get("enabled")
            and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider "
                              "enabled/configured; "
                              "local explanations "
                              "remain available"}
        result = assistant.ask(
            "Explain this Dayo virtualization/"
            "container/sandbox output in simple "
            "language and suggest safe next steps. "
            "Do not suggest exposing services "
            "externally or disabling security "
            "features:\n" + str(text)[:3000])
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer")
                      or result.get("text") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "note": "AI text only — review "
                        "before acting"}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation failed: "
                          f"{exc}"}
