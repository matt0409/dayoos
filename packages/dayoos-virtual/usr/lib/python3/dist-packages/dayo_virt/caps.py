"""Capability detection (Phase 29 §1/§3).

Probes the real host: CPU virtualization flags, /dev/kvm
presence + permissions, loaded KVM modules, user
namespaces, firmware files, toolchain presence, host
resources, and (when virsh exists) a bounded libvirt
probe. Every probe is injectable for tests. Verdicts
never claim acceleration that was not verified, and
"binary exists" never implies "service works".
"""

import os
import platform
import shutil
from pathlib import Path

TOOLS = ("qemu-system-x86_64", "qemu-system-aarch64",
         "qemu-img", "virsh", "virt-install", "podman",
         "docker", "bwrap", "firejail", "systemd-nspawn",
         "ip", "wine", "spicy", "virt-manager")

OVMF_CANDIDATES = (
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/OVMF/OVMF_CODE_4M.fd",
    "/usr/share/qemu-efi-aarch64/QEMU_EFI.fd",
    "/usr/share/edk2/x64/OVMF_CODE.fd",
    "/usr/share/AAVMF/AAVMF_CODE.fd",
)
OVMF_VARS_CANDIDATES = (
    "/usr/share/OVMF/OVMF_VARS.fd",
    "/usr/share/OVMF/OVMF_VARS_4M.fd",
    "/usr/share/qemu-efi-aarch64/vars-template-pflash.raw",
    "/usr/share/edk2/x64/OVMF_VARS.fd",
    "/usr/share/AAVMF/AAVMF_VARS.fd",
)


def parse_cpu_flags(cpuinfo_text):
    flags = set()
    for line in (cpuinfo_text or "").splitlines():
        if line.startswith("flags"):
            flags.update(line.split(":", 1)[-1].split())
            break
    return {"vmx": "vmx" in flags, "svm": "svm" in flags,
            "flags_present": bool(flags)}


def read_cpu_flags(cpuinfo_path="/proc/cpuinfo"):
    try:
        text = Path(cpuinfo_path).read_text(
            errors="replace")
    except OSError:
        return {"vmx": False, "svm": False,
                "flags_present": False}
    return parse_cpu_flags(text)


def kvm_state(dev_path="/dev/kvm",
              access_fn=os.access):
    path = Path(dev_path)
    if not path.exists():
        return {"device": False, "readable": False,
                "writable": False, "state": "missing",
                "detail": "/dev/kvm does not exist — "
                          "KVM kernel modules are not "
                          "loaded (or no hardware "
                          "support)"}
    readable = access_fn(path, os.R_OK)
    writable = access_fn(path, os.W_OK)
    if readable and writable:
        state = "ok"
        detail = "KVM device present and accessible"
    elif readable:
        state = "read-only"
        detail = "KVM device present but not writable — " \
                 "add your user to the kvm group"
    else:
        state = "no-permission"
        detail = "KVM device present but not accessible " \
                 "— add your user to the kvm group"
    return {"device": True, "readable": readable,
            "writable": writable, "state": state,
            "detail": detail}


def kvm_modules(sysfs="/sys/module"):
    base = Path(sysfs)
    loaded = []
    for name in ("kvm", "kvm_intel", "kvm_amd"):
        if (base / name).is_dir():
            loaded.append(name)
    return {"loaded": loaded,
            "detail": ("KVM modules loaded: "
                       + ", ".join(loaded))
            if loaded else "no KVM modules loaded"}


def userns_state(proc_sys="/proc/sys/kernel",
                 user_ns_path="/proc/sys/user"):
    base = Path(proc_sys)
    state = {"clone_allowed": None,
             "max_user_namespaces": None}
    clone = base / "unprivileged_userns_clone"
    if clone.is_file():
        try:
            state["clone_allowed"] = \
                clone.read_text().strip() == "1"
        except OSError:
            pass
    maxns = Path(user_ns_path) / "max_user_namespaces"
    if maxns.is_file():
        try:
            state["max_user_namespaces"] = int(
                maxns.read_text().strip())
        except (OSError, ValueError):
            pass
    if state["clone_allowed"] is False:
        verdict = "unprivileged user namespaces disabled"
    elif state["max_user_namespaces"] == 0:
        verdict = "unprivileged user namespaces disabled " \
                  "(max_user_namespaces=0)"
    else:
        verdict = "unprivileged user namespaces likely " \
                  "available (rootless containers/sandbox)"
    state["detail"] = verdict
    return state


def firmware_state(code_candidates=OVMF_CANDIDATES,
                   vars_candidates=OVMF_VARS_CANDIDATES):
    code = next((p for p in code_candidates
                 if Path(p).is_file()), None)
    vars_ = next((p for p in vars_candidates
                  if Path(p).is_file()), None)
    return {
        "uefi_code": code, "uefi_vars_template": vars_,
        "uefi_available": bool(code and vars_),
        "detail": "UEFI (OVMF) firmware found"
        if code and vars_ else
        "no complete OVMF firmware set found — "
        "UEFI guests need the ovmf package (App Center)",
    }


def parse_meminfo(text):
    values = {}
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try:
                values[parts[0][:-1]] = int(parts[1])
            except ValueError:
                continue
    total_kib = values.get("MemTotal")
    avail_kib = values.get("MemAvailable")
    return {
        "mem_total_mib": round(total_kib / 1024)
        if total_kib else None,
        "mem_available_mib": round(avail_kib / 1024)
        if avail_kib else None,
    }


def host_resources(meminfo_path="/proc/meminfo"):
    info = {"cpus": os.cpu_count() or 0}
    try:
        info.update(parse_meminfo(
            Path(meminfo_path).read_text(
                errors="replace")))
    except OSError:
        info.update({"mem_total_mib": None,
                     "mem_available_mib": None})
    try:
        usage = shutil.disk_usage(str(Path.home()))
        info["home_free_gib"] = round(
            usage.free / (1024 ** 3), 1)
    except OSError:
        info["home_free_gib"] = None
    info["machine"] = platform.machine()
    info["kernel"] = platform.release()
    return info


def detect_tools(which_fn=shutil.which):
    return {tool: {"present": which_fn(tool) is not None,
                   "path": which_fn(tool)}
            for tool in TOOLS}


def libvirt_probe(virsh_path, uri="qemu:///session",
                  runner=None, timeout=10):
    """Bounded real probe; only when virsh exists."""
    if not virsh_path:
        return {"probed": False, "ok": False,
                "detail": "virsh not installed"}
    from . import proc as _proc
    argv = [virsh_path, "-c", uri, "list", "--all"]
    try:
        rc, out, err = _proc.run(argv, timeout=timeout,
                                 runner=runner)
    except _proc.ProcError as exc:
        return {"probed": True, "ok": False,
                "uri": uri, "detail": str(exc)}
    if rc != 0:
        return {"probed": True, "ok": False,
                "uri": uri,
                "detail": (err or out).strip()[:300]
                or "libvirt not reachable"}
    domains = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and \
                (parts[0].isdigit() or parts[0] == "-") \
                and parts[1] != "Name":
            domains.append(parts[1])
    return {"probed": True, "ok": True, "uri": uri,
            "domains": domains,
            "detail": f"libvirt reachable ({uri})"}


def container_runtime(tools):
    if tools.get("podman", {}).get("present"):
        return "podman"
    if tools.get("docker", {}).get("present"):
        return "docker"
    return None


def full_report(which_fn=shutil.which, runner=None,
                virsh_uri="qemu:///session"):
    flags = read_cpu_flags()
    kvm = kvm_state()
    tools = detect_tools(which_fn)
    fw = firmware_state()
    virsh_path = tools.get("virsh", {}).get("path")
    probe = libvirt_probe(virsh_path, uri=virsh_uri,
                          runner=runner) \
        if virsh_path else {"probed": False,
                            "ok": False,
                            "detail": "virsh not "
                                      "installed"}
    host = host_resources()
    runtime = container_runtime(tools)
    kvm_ready = bool(kvm["state"] == "ok"
                     and (flags["vmx"] or flags["svm"]))
    vm_ready = bool(kvm_ready and tools["virsh"]
                    ["present"] and probe.get("ok"))
    reasons = []
    if not (flags["vmx"] or flags["svm"]):
        reasons.append("CPU lacks vmx/svm — KVM hardware "
                       "acceleration unavailable "
                       "(software emulation only)")
    if kvm["state"] != "ok":
        reasons.append(kvm["detail"])
    if not tools["qemu-system-x86_64"]["present"]:
        reasons.append("qemu-system not installed (App "
                       "Center: qemu-system-x86)")
    if not tools["virsh"]["present"]:
        reasons.append("libvirt (virsh) not installed "
                       "(App Center: libvirt-clients)")
    elif not probe.get("ok"):
        reasons.append("libvirt daemon not reachable: "
                       + probe.get("detail", ""))
    return {
        "cpu_flags": flags,
        "kvm": kvm,
        "kvm_modules": kvm_modules(),
        "userns": userns_state(),
        "firmware": fw,
        "tools": tools,
        "host": host,
        "libvirt": probe,
        "container_runtime": runtime,
        "kvm_ready": kvm_ready,
        "vm_ready": vm_ready,
        "container_ready": runtime is not None,
        "sandbox_ready": bool(
            tools["bwrap"]["present"]
            or tools["firejail"]["present"]),
        "verdicts": {
            "virtual_machines": (
                "ready" if vm_ready else
                "kvm-only (libvirt missing)"
                if kvm_ready else "unavailable"),
            "containers": "ready" if runtime else
            "unavailable",
            "sandbox": "ready" if (
                tools["bwrap"]["present"]
                or tools["firejail"]["present"])
            else "unavailable",
        },
        "reasons": reasons,
    }
