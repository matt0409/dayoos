"""Virtual machine definitions & lifecycle (Phase 29 §2–§4).

Definitions are libvirt domain XML generated with
ElementTree plus a `vm.json` sidecar (documented format
`dayo-vm` v1) stored under the data home. Lifecycle is
structured `virsh` argv against the configured URI
(session by default — no root needed). Resource asks
beyond host headroom produce warnings, never silent
over-allocation. Destructive operations require
explicit confirmation. When libvirt/qemu are absent,
every operation reports that honestly.
"""

import json
import re
import shutil
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.dom import minidom

from . import audit, caps, config as _cfg, guests, proc as _proc

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
NETWORK_MODES = ("nat", "isolated", "bridged", "none")
DISPLAYS = ("spice", "vnc", "none")
DISK_FORMATS = ("qcow2", "raw", "vmdk", "vhdx", "vhd",
                "vdi")


class VmError(Exception):
    pass


def _validate_name(name):
    text = str(name or "").strip()
    if not text or not _NAME_RE.match(text) \
            or len(text) > 64:
        raise VmError(
            f"invalid VM name {name!r} (letters, digits, "
            f"'.', '_', '-' up to 64 chars)")
    return text


def machine_dir(name):
    return _cfg.machines_dir() / _validate_name(name)


def _sub(parent, tag, text=None, **attrs):
    elem = ET.SubElement(parent, tag)
    for key, value in attrs.items():
        if value is not None:
            elem.set(key, str(value))
    if text is not None:
        elem.text = str(text)
    return elem


def build_domain_xml(spec, caps_report=None):
    """Render libvirt domain XML from a validated spec."""
    name = spec["name"]
    root_attrs = {"type": "kvm"}
    domain = ET.Element("domain", root_attrs)
    _sub(domain, "name", name)
    _sub(domain, "uuid", spec.get("uuid")
         or str(uuid.uuid4()))
    mem = _sub(domain, "memory", int(spec["memory_mib"]),
               unit="MiB")
    _sub(domain, "currentMemory", int(spec["memory_mib"]),
         unit="MiB")
    _sub(domain, "vcpu", int(spec["vcpus"]),
         placement="static")
    os_elem = _sub(domain, "os")
    firmware = spec.get("firmware", "bios")
    attrs = {"arch": "x86_64", "machine": spec.get(
        "machine", "q35"), "type": "hvm"}
    if firmware == "uefi":
        attrs["firmware"] = "efi"
        _sub(os_elem, "loader", readonly="yes",
             type="pflash",
             text=spec.get("uefi_code", ""))
        _sub(os_elem, "nvram",
             text=spec.get("uefi_vars", ""))
    _sub(os_elem, "type", spec.get("os_type", "hvm"),
         **attrs)
    _sub(os_elem, "boot", dev="hd")
    if spec.get("iso"):
        _sub(os_elem, "boot", dev="cdrom")
    cpu = _sub(domain, "cpu", mode=spec.get(
        "cpu_mode", "host-passthrough")
        if spec.get("kvm_ready") else "custom")
    if not spec.get("kvm_ready"):
        _sub(cpu, "model", "qemu64", fallback="allow")
    features = _sub(domain, "features")
    _sub(features, "acpi")
    _sub(features, "apic")
    if firmware == "uefi":
        _sub(features, "smm", state="on")
    _sub(domain, "clock", offset="localtime")
    on_reboot = _sub(domain, "on_poweroff", "destroy")
    _sub(domain, "on_reboot", "restart")
    _sub(domain, "on_crash", "destroy")
    devices = _sub(domain, "devices")
    _sub(devices, "emulator", "/usr/bin/qemu-system-x86_64")

    disk = _sub(devices, "disk", type="file", device="disk")
    _sub(disk, "driver", name="qemu",
         type=spec.get("disk_format", "qcow2"))
    disk_path = spec.get("disk_path") or str(
        machine_dir(name) / f"{name}.img")
    _sub(disk, "source", file=disk_path)
    _sub(disk, "target", dev="vda", bus="virtio")
    _sub(disk, "address", type="pci", slot="0x05")
    if spec.get("iso"):
        cd = _sub(devices, "disk", type="file",
                  device="cdrom")
        _sub(cd, "driver", name="qemu", type="raw")
        _sub(cd, "source", file=spec["iso"])
        _sub(cd, "target", dev="sda", bus="sata")
        _sub(cd, "readonly")

    net_mode = spec.get("network_mode", "nat")
    if net_mode != "none":
        iface = _sub(devices, "interface", type="network")
        _sub(iface, "source", network=spec.get(
            "network_name") or "default")
        _sub(iface, "model", type="virtio")
        _sub(iface, "address", type="pci", slot="0x03")

    display = spec.get("display", "spice")
    if display == "spice":
        gfx = _sub(devices, "graphics", type="spice",
                   autoport="yes")
        _sub(gfx, "listen", type="address",
             address="127.0.0.1")
    elif display == "vnc":
        _sub(devices, "graphics", type="vnc", autoport="yes")
    _sub(devices, "video")
    model = devices.find("video")
    _sub(model, "model", type="qxl" if display == "spice"
         else "virtio")
    _sub(devices, "memballoon", model="virtio")
    _sub(devices, "rng", model="virtio")
    rng = devices.find("rng")
    _sub(rng, "backend", model="random",
         text="/dev/urandom")

    rough = minidom.parseString(
        ET.tostring(domain)).toprettyxml(indent="  ")
    return rough


def resource_warnings(spec, host):
    warnings = []
    cpus = host.get("cpus") or 0
    total = host.get("mem_total_mib") or 0
    avail = host.get("mem_available_mib") or 0
    if cpus and spec["vcpus"] > cpus:
        warnings.append(
            f"requested {spec['vcpus']} vCPUs but host "
            f"has {cpus} cores — the guest will be slow "
            f"and oversubscribed")
    if total and spec["memory_mib"] > total:
        warnings.append(
            f"requested {spec['memory_mib']} MiB RAM but "
            f"host total is {total} MiB — the guest "
            f"cannot start safely")
    elif avail and spec["memory_mib"] > avail:
        warnings.append(
            f"requested {spec['memory_mib']} MiB but "
            f"only {avail} MiB is currently available — "
            f"starting now may swap the host")
    free = host.get("home_free_gib")
    disk_gib = spec.get("disk_size_gib", 0)
    if free is not None and disk_gib > free:
        warnings.append(
            f"virtual disk needs {disk_gib} GiB but "
            f"home has {free} GiB free")
    if spec["vcpus"] >= cpus and cpus:
        warnings.append(
            "guest would take every host core — leave "
            "at least one for the host desktop")
    return warnings


def _host_headroom_ok(spec, host):
    total = host.get("mem_total_mib") or 0
    return not total or spec["memory_mib"] <= total


def validate_spec(spec):
    _validate_name(spec.get("name"))
    if not isinstance(spec.get("vcpus"), int) \
            or not (1 <= spec["vcpus"] <= 64):
        raise VmError("vcpus must be an integer 1..64")
    if not isinstance(spec.get("memory_mib"), int) \
            or not (128 <= spec["memory_mib"] <= 1048576):
        raise VmError(
            "memory_mib must be 128..1048576")
    if spec.get("disk_format", "qcow2") \
            not in DISK_FORMATS:
        raise VmError(
            f"disk_format must be one of "
            f"{', '.join(DISK_FORMATS)}")
    if spec.get("network_mode", "nat") \
            not in NETWORK_MODES:
        raise VmError(
            f"network_mode must be one of "
            f"{', '.join(NETWORK_MODES)}")
    if spec.get("display", "spice") not in DISPLAYS:
        raise VmError(
            f"display must be one of {', '.join(DISPLAYS)}")
    firmware = spec.get("firmware", "bios")
    if firmware not in ("bios", "uefi"):
        raise VmError("firmware must be 'bios' or 'uefi'")
    return spec


def create_vm(spec, runner=None, caps_report=None,
              confirm_oversize=False):
    """Create (and optionally define) a VM.

    Steps: validate -> resources check -> create disk
    image with qemu-img (when available) -> write XML +
    sidecar -> `virsh define`. The disk image is never
    overwritten: an existing path aborts creation.
    """
    spec = dict(spec)
    report = caps_report or caps.full_report(runner=runner)
    host = report.get("host", {})
    spec.setdefault("kvm_ready", report.get("kvm_ready"))
    firmware_pref = spec.get("firmware", "auto")
    if firmware_pref == "auto":
        spec["firmware"] = "uefi" if report["firmware"][
            "uefi_available"] else "bios"
    elif firmware_pref == "uefi" \
            and not report["firmware"]["uefi_available"]:
        raise VmError(
            "UEFI requested but OVMF firmware is not "
            "installed: " + report["firmware"]["detail"])
    spec = validate_spec(spec)
    if spec.get("firmware") == "uefi":
        spec.setdefault("uefi_code",
                        report["firmware"]["uefi_code"])
        spec.setdefault("uefi_vars",
                        report["firmware"]
                        ["uefi_vars_template"])
    warnings = resource_warnings(spec, host)
    if warnings and not _host_headroom_ok(spec, host) \
            and not confirm_oversize:
        raise VmError(
            "unsafe resource allocation: "
            + "; ".join(warnings)
            + " (pass confirm_oversize=True only after "
            "reviewing)")
    mdir = machine_dir(spec["name"])
    if mdir.exists():
        raise VmError(f"VM already exists: {spec['name']}")
    disk_path = spec.get("disk_path") or str(
        mdir / f"{spec['name']}.img")
    if Path(disk_path).exists():
        raise VmError(
            f"refusing to overwrite existing disk image: "
            f"{disk_path}")
    mdir.mkdir(parents=True, exist_ok=True)
    qemu_img = _proc.which("qemu-img")
    disk_created = False
    if qemu_img or runner is not None:
        from . import disks as _disks
        made = _disks.create_disk(
            disk_path, spec.get("disk_size_gib", 20),
            spec.get("disk_format", "qcow2"),
            runner=runner, overwrite=False)
        disk_created = bool(made.get("created"))
    spec["disk_path"] = disk_path
    spec.setdefault("uuid", str(uuid.uuid4()))
    spec["format"] = _cfg.VM_FORMAT
    spec["format_version"] = _cfg.VM_FORMAT_VERSION
    spec["guest_id"] = spec.get("guest_id", "other-linux")
    xml_text = build_domain_xml(spec, report)
    (mdir / "domain.xml").write_text(xml_text)
    (mdir / "vm.json").write_text(
        json.dumps(spec, indent=2) + "\n")
    defined = False
    define_detail = "not defined (libvirt unavailable)"
    virsh = _proc.which("virsh")
    if virsh or runner is not None:
        rc, out, err = _run_virsh(
            ["define", str(mdir / "domain.xml")],
            runner=runner)
        defined = rc == 0
        define_detail = ((out or err or "").strip()
                         [:300] or define_detail)
    audit.record("vm.create", spec["name"],
                 vcpus=spec["vcpus"],
                 memory_mib=spec["memory_mib"],
                 defined=defined)
    return {"created": spec["name"], "dir": str(mdir),
            "disk_path": disk_path,
            "disk_created": disk_created,
            "defined": defined,
            "define_detail": define_detail,
            "warnings": warnings,
            "firmware": spec.get("firmware")}


def load_spec(name):
    mdir = machine_dir(name)
    vm_json = mdir / "vm.json"
    if not vm_json.is_file():
        raise VmError(f"unknown VM: {name}")
    return json.loads(vm_json.read_text())


def list_local():
    base = _cfg.machines_dir()
    out = []
    if base.is_dir():
        for entry in sorted(base.iterdir()):
            if (entry / "vm.json").is_file():
                try:
                    spec = json.loads(
                        (entry / "vm.json").read_text())
                except (OSError, ValueError):
                    continue
                out.append({
                    "name": spec.get("name",
                                     entry.name),
                    "guest_id": spec.get("guest_id"),
                    "vcpus": spec.get("vcpus"),
                    "memory_mib": spec.get("memory_mib"),
                    "firmware": spec.get("firmware"),
                    "disk_path": spec.get("disk_path"),
                    "defined_locally": True,
                })
    return {"machines": out, "count": len(out)}


def _run_virsh(args, runner=None, timeout=60):
    virsh = _proc.which("virsh")
    if not virsh and runner is None:
        raise VmError(
            "virsh not installed (App Center: "
            "libvirt-clients) — lifecycle actions "
            "unavailable")
    uri = _cfg.load_state().get("virsh_uri",
                                "qemu:///session")
    argv = [virsh or "virsh", "-c", uri, *args]
    try:
        return _proc.run(argv, timeout=timeout,
                         runner=runner)
    except _proc.ProcError as exc:
        raise VmError(str(exc)) from exc


def parse_virsh_list(text):
    """Parse `virsh list --all` table output."""
    rows = []
    for line in (text or "").splitlines():
        parts = line.split()
        # columns: Id Name State... (Id is "-" when off)
        if len(parts) >= 3 and \
                (parts[0].isdigit() or parts[0] == "-") \
                and parts[1] != "Name":
            rows.append({
                "id": parts[0],
                "name": parts[1],
                "state": " ".join(parts[2:]),
            })
    return rows


def list_domains(runner=None):
    rc, out, err = _run_virsh(["list", "--all"],
                              runner=runner)
    if rc != 0:
        raise VmError((err or out).strip()[:300])
    return {"domains": parse_virsh_list(out)}


def domain_info(name, runner=None):
    fields = {}
    for args in (["dominfo", name],):
        rc, out, err = _run_virsh(args, runner=runner)
        if rc != 0:
            raise VmError((err or out).strip()[:300])
        for line in out.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip().lower()
                       .replace(" ", "_")] = \
                    value.strip()
    return {"name": name, "info": fields}


def _action(name, verb_args, action, runner=None):
    rc, out, err = _run_virsh(
        [*verb_args, name], runner=runner)
    if rc != 0:
        raise VmError(
            f"{action} failed for {name}: "
            f"{(err or out).strip()[:300]}")
    audit.record("vm." + action, name)
    return {"ok": True, "action": action,
            "name": name,
            "output": (out or "").strip()[:300]}


def start(name, runner=None):
    return _action(name, ["start"], "start", runner)


def shutdown(name, runner=None):
    return _action(name, ["shutdown"], "shutdown",
                   runner)


def poweroff(name, runner=None):
    return _action(name, ["destroy"], "poweroff",
                   runner)


def pause(name, runner=None):
    return _action(name, ["suspend"], "pause", runner)


def resume(name, runner=None):
    return _action(name, ["resume"], "resume", runner)


def reboot(name, runner=None):
    return _action(name, ["reboot"], "reboot", runner)


def _try_local(name):
    path = machine_dir(name) / "vm.json"
    return path.is_file()


def delete_vm(name, confirm=False, remove_disks=False,
              runner=None):
    """Undefine a VM; disks removed only on request."""
    _validate_name(name)
    if not confirm:
        raise VmError(
            "deleting a VM requires explicit "
            "confirmation")
    spec = None
    if _try_local(name):
        spec = load_spec(name)
    rc, out, err = _run_virsh(
        ["destroy", name], runner=runner)
    # destroy may fail if already off — continue
    args = ["undefine", name]
    if remove_disks:
        args.append("--remove-all-storage")
    rc, out, err = _run_virsh(args, runner=runner)
    if rc != 0:
        raise VmError(
            f"undefine failed for {name}: "
            f"{(err or out).strip()[:300]}")
    retained_disk = None
    if spec and spec.get("disk_path"):
        disk = Path(spec["disk_path"])
        if remove_disks:
            # virsh --remove-all-storage handles disks
            # registered in the domain; remove our local
            # copy too when it lives in our data home
            if disk.is_file() and \
                    _cfg.data_home() in disk.parents:
                disk.unlink()
        elif disk.is_file():
            mdir_pre = machine_dir(name)
            if disk.parent == mdir_pre:
                # keep the image as an unused disk rather
                # than deleting it with the machine dir
                pool = _cfg.disks_dir()
                pool.mkdir(parents=True, exist_ok=True)
                moved = pool / disk.name
                if moved.exists():
                    moved = pool / (name + "-" + disk.name)
                shutil.move(str(disk), str(moved))
                retained_disk = str(moved)
            else:
                retained_disk = str(disk)
    mdir = machine_dir(name)
    if mdir.is_dir():
        shutil.rmtree(mdir)
    audit.record("vm.delete", name,
                 remove_disks=bool(remove_disks))
    return {"deleted": name,
            "disks_removed": bool(remove_disks),
            "retained_disk": retained_disk,
            "note": ("disk image kept on disk (unused) "
                     + retained_disk if retained_disk
                     else "no disk retained")}


def import_xml(xml_path, name=None, runner=None):
    """Import an existing libvirt domain XML file."""
    src = Path(xml_path)
    if not src.is_file():
        raise VmError(f"XML file missing: {xml_path}")
    try:
        tree = ET.parse(str(src))
    except ET.ParseError as exc:
        raise VmError(f"invalid domain XML: {exc}") \
            from exc
    domain = tree.getroot()
    if domain.tag != "domain":
        raise VmError("XML root is not <domain>")
    name_elem = domain.find("name")
    vm_name = _validate_name(
        name or (name_elem.text if name_elem is not None
                 else None) or src.stem)
    mdir = machine_dir(vm_name)
    if mdir.exists():
        raise VmError(f"VM already exists: {vm_name}")
    mdir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, mdir / "domain.xml")
    spec = {"format": _cfg.VM_FORMAT,
            "format_version": _cfg.VM_FORMAT_VERSION,
            "name": vm_name,
            "guest_id": "other-linux",
            "imported_xml": str(src),
            "vcpus": int(domain.findtext("vcpu") or 1),
            "memory_mib": int(
                (domain.find("memory").text
                 if domain.find("memory") is not None
                 else 1024)),
            "firmware": "uefi" if domain.find(
                "os/loader") is not None else "bios",
            "network_mode": "nat", "display": "spice",
            "disk_format": "qcow2", "disk_path": None}
    (mdir / "vm.json").write_text(
        json.dumps(spec, indent=2) + "\n")
    defined, detail = False, "not defined"
    if _proc.which("virsh") or runner is not None:
        rc, out, err = _run_virsh(
            ["define", str(mdir / "domain.xml")],
            runner=runner)
        defined = rc == 0
        detail = ((out or err or "").strip()[:300])
    audit.record("vm.import", vm_name)
    return {"imported": vm_name, "defined": defined,
            "detail": detail}


# ----------------------------------------------------- #
# Snapshots (libvirt external snapshots via virsh)
# ----------------------------------------------------- #

def snapshot_create(name, snapshot_name, runner=None):
    snap = str(snapshot_name or "").strip()
    if not _NAME_RE.match(snap):
        raise VmError(f"invalid snapshot name "
                      f"{snapshot_name!r}")
    return _snapshot_create(name, snap, runner)


def _snapshot_create(name, snap, runner):
    rc, out, err = _run_virsh(
        ["snapshot-create-as", name, snap],
        runner=runner)
    if rc != 0:
        raise VmError(
            f"snapshot failed: {(err or out)[:300]}")
    audit.record("vm.snapshot-create", name, snap=snap)
    return {"ok": True, "snapshot": snap,
            "name": name}


def snapshot_list(name, runner=None):
    rc, out, err = _run_virsh(
        ["snapshot-list", name], runner=runner)
    if rc != 0:
        raise VmError((err or out).strip()[:300])
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] not in (
                "Name", "-----"):
            rows.append({
                "name": parts[0],
                "state": parts[1] if len(parts) > 1
                else ""})
    return {"snapshots": rows}


def snapshot_revert(name, snapshot_name,
                    runner=None):
    rc, out, err = _run_virsh(
        ["snapshot-revert", name, snapshot_name,
         "--running"], runner=runner)
    if rc != 0:
        raise VmError(
            f"revert failed: {(err or out)[:300]}")
    audit.record("vm.snapshot-revert", name,
                 snap=snapshot_name)
    return {"ok": True, "reverted_to": snapshot_name}


def snapshot_delete(name, snapshot_name,
                    confirm=False, runner=None):
    if not confirm:
        raise VmError(
            "deleting a snapshot requires explicit "
            "confirmation")
    rc, out, err = _run_virsh(
        ["snapshot-delete", name, snapshot_name],
        runner=runner)
    if rc != 0:
        raise VmError(
            f"snapshot delete failed: "
            f"{(err or out)[:300]}")
    audit.record("vm.snapshot-delete", name,
                 snap=snapshot_name)
    return {"ok": True, "deleted": snapshot_name}
