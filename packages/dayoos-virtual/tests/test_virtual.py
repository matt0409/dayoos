"""Phase 29 tests — Virtualization, Containers & Sandbox.

The sandbox has no qemu/libvirt/podman/bubblewrap and
no /dev/kvm, so live execution is capability-gated and
reported honestly (asserted where relevant). XML/argv
builders, parsers, safety gates, and state handling are
proven with fixtures and fake runners; disk/backup/
sandbox-planning paths run for real where possible.
"""

import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve()
PKG = HERE.parents[1]
sys.path.insert(0, str(PKG / "usr/lib/python3"
                        / "dist-packages"))

_TMP = tempfile.mkdtemp(prefix="dayo-virt-test-")
os.environ.setdefault("HOME", _TMP)
os.environ["DAYO_VIRT_HOME"] = str(Path(_TMP) / ".cfg")
os.environ["DAYO_VIRT_DATA"] = str(Path(_TMP) / ".data")

from dayo_virt import aiassist, audit, backup, caps  # noqa: E402
from dayo_virt import config as _cfg  # noqa: E402
from dayo_virt import containers as _ct, disks, engine  # noqa: E402
from dayo_virt import guests, images, monitor  # noqa: E402
from dayo_virt import networks, sandbox, studioenv  # noqa: E402
from dayo_virt import vms  # noqa: E402

CPUINFO_VMX = "flags\t\t: fpu vmx hypervisor sse4_1\n"
CPUINFO_PLAIN = "flags\t\t: fpu sse4_1\n"


def fake_runner(*responses):
    """Each call pops (rc, out, err); records argv."""
    calls = []
    queue = list(responses)

    def runner(argv, timeout):
        calls.append(list(argv))
        if queue:
            return queue.pop(0)
        return (0, "", "")
    runner.calls = calls
    return runner


def ok_runner(out=""):
    return fake_runner((0, out, ""))


def base_spec(**over):
    spec = {"name": "testvm", "vcpus": 2,
            "memory_mib": 2048, "disk_size_gib": 20,
            "disk_format": "qcow2", "firmware": "bios",
            "network_mode": "nat", "display": "spice",
            "guest_id": "debian", "kvm_ready": False}
    spec.update(over)
    return spec


def fake_caps_report(**over):
    report = {
        "kvm_ready": False,
        "firmware": {"uefi_available": False,
                     "uefi_code": None,
                     "uefi_vars_template": None,
                     "detail": "no ovmf"},
        "host": {"cpus": 4, "mem_total_mib": 16384,
                 "mem_available_mib": 8192,
                 "home_free_gib": 500.0},
    }
    report.update(over)
    return report


class CapsTests(unittest.TestCase):
    def test_parse_cpu_flags(self):
        self.assertTrue(caps.parse_cpu_flags(
            CPUINFO_VMX)["vmx"])
        self.assertFalse(caps.parse_cpu_flags(
            CPUINFO_PLAIN)["vmx"])
        self.assertTrue(caps.parse_cpu_flags(
            "flags: svm")["svm"])

    def test_kvm_state(self):
        missing = caps.kvm_state("/nonexistent/kvm")
        self.assertEqual(missing["state"], "missing")
        dev = Path(tempfile.mkdtemp()) / "kvm"
        dev.touch()
        yes = caps.kvm_state(str(dev),
                             access_fn=lambda p, m: True)
        self.assertEqual(yes["state"], "ok")
        no = caps.kvm_state(str(dev),
                            access_fn=lambda p, m: False)
        self.assertEqual(no["state"], "no-permission")

    def test_firmware_state(self):
        tmp = Path(tempfile.mkdtemp())
        code = tmp / "OVMF_CODE.fd"
        vars_ = tmp / "OVMF_VARS.fd"
        code.touch()
        vars_.touch()
        state = caps.firmware_state((str(code),),
                                    (str(vars_),))
        self.assertTrue(state["uefi_available"])
        empty = caps.firmware_state((str(tmp / "no"),),
                                    (str(tmp / "no"),))
        self.assertFalse(empty["uefi_available"])

    def test_parse_meminfo(self):
        info = caps.parse_meminfo(
            "MemTotal:       16384000 kB\n"
            "MemAvailable:  8192000 kB\n")
        self.assertGreater(info["mem_total_mib"], 10000)

    def test_detect_tools_injected(self):
        tools = caps.detect_tools(
            which_fn=lambda t: "/usr/bin/" + t
            if t in ("podman", "bwrap") else None)
        self.assertTrue(tools["podman"]["present"])
        self.assertFalse(tools["virsh"]["present"])

    def test_libvirt_probe_fake(self):
        runner = fake_runner(
            (0, " Id   Name   State\n"
                "----------------------\n"
                " 1    alpha  running\n", ""))
        probe = caps.libvirt_probe("/usr/bin/virsh",
                                   runner=runner)
        self.assertTrue(probe["ok"])
        self.assertEqual(probe["domains"], ["alpha"])
        bad = caps.libvirt_probe(
            "/usr/bin/virsh",
            runner=fake_runner((1, "", "no daemon")))
        self.assertFalse(bad["ok"])
        absent = caps.libvirt_probe(None)
        self.assertFalse(absent["probed"])

    def test_full_report_sandbox_honest(self):
        report = caps.full_report()
        self.assertFalse(report["kvm_ready"])
        self.assertIn("unavailable",
                      report["verdicts"]
                      ["virtual_machines"])
        self.assertTrue(report["reasons"])


class GuestTests(unittest.TestCase):
    def test_registry_statuses(self):
        listing = guests.list_guests()
        statuses = {g["id"]: g["status"]
                    for g in listing["guests"]}
        self.assertEqual(statuses["macos"],
                         "Unsupported")
        self.assertEqual(statuses["windows"],
                         "Partial")
        self.assertEqual(statuses["bsd"],
                         "Experimental")
        for guest in listing["guests"]:
            self.assertIn(guest["status"],
                          listing["statuses"])

    def test_windows_license_note(self):
        win = guests.get_guest("windows")
        self.assertIn("license", win["notes"].lower())
        self.assertIsNone(guests.get_guest("nope"))


class VmXmlTests(unittest.TestCase):
    def test_bios_spice_nat(self):
        xml = vms.build_domain_xml(base_spec())
        ET.fromstring(xml)
        self.assertIn('type="spice"', xml)
        self.assertIn('network="default"', xml)
        self.assertIn("qemu64", xml)  # no KVM -> custom
        self.assertNotIn("loader", xml)

    def test_uefi(self):
        xml = vms.build_domain_xml(base_spec(
            firmware="uefi",
            uefi_code="/OVMF_CODE.fd",
            uefi_vars="/OVMF_VARS.fd"))
        ET.fromstring(xml)
        self.assertIn('type="pflash"', xml)
        self.assertIn("smm", xml)

    def test_kvm_host_passthrough(self):
        xml = vms.build_domain_xml(
            base_spec(kvm_ready=True))
        self.assertIn("host-passthrough", xml)
        self.assertNotIn("qemu64", xml)

    def test_iso_and_no_network(self):
        xml = vms.build_domain_xml(base_spec(
            iso="/tmp/x.iso", network_mode="none",
            display="none"))
        self.assertIn("cdrom", xml)
        self.assertNotIn("<interface", xml)
        self.assertNotIn("<graphics", xml)

    def test_validate_spec_rejects(self):
        for bad in ({"name": "bad name!"},
                    {"vcpus": 0},
                    {"memory_mib": 64},
                    {"disk_format": "zip"},
                    {"network_mode": "wifi"},
                    {"firmware": "auto"}):
            spec = base_spec()
            spec.update(bad)
            with self.assertRaises(vms.VmError):
                vms.validate_spec(spec)

    def test_resource_warnings(self):
        host = {"cpus": 4, "mem_total_mib": 16384,
                "mem_available_mib": 8192,
                "home_free_gib": 500.0}
        clean = vms.resource_warnings(base_spec(), host)
        self.assertEqual(clean, [])
        huge = vms.resource_warnings(
            base_spec(memory_mib=32768, vcpus=8,
                      disk_size_gib=9999), host)
        joined = " ".join(huge)
        self.assertIn("cannot start safely", joined)
        self.assertIn("oversubscribed", joined)
        self.assertIn("GiB free", joined)


class VmLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.data = self.dir / "data"
        os.environ["DAYO_VIRT_DATA"] = str(self.data)

    def _vm_runner(self, define_out="Domain defined"):
        calls = []

        def runner(argv, timeout):
            calls.append(list(argv))
            text = " ".join(argv)
            if "qemu-img" in text:
                for token in argv:
                    if token.endswith(".img") \
                            or token.endswith(".qcow2"):
                        Path(token).parent.mkdir(
                            parents=True, exist_ok=True)
                        Path(token).touch(exist_ok=True)
                return (0, "created", "")
            if "list" in argv and "virsh" in text:
                return (0, "", "")
            return (0, define_out, "")
        runner.calls = calls
        return runner

    def test_create_vm_full_flow_fake(self):
        runner = self._vm_runner()
        result = vms.create_vm(
            base_spec(), runner=runner,
            caps_report=fake_caps_report())
        self.assertEqual(result["created"], "testvm")
        mdir = Path(result["dir"])
        self.assertTrue((mdir / "domain.xml").is_file())
        self.assertTrue((mdir / "vm.json").is_file())
        self.assertTrue(result["defined"])
        ET.parse(str(mdir / "domain.xml"))
        # virsh define was actually invoked
        self.assertTrue(any("define" in a
                            for a in runner.calls
                            for a in [a]))

    def test_create_vm_duplicate_refused(self):
        runner = self._vm_runner()
        vms.create_vm(base_spec(), runner=runner,
                      caps_report=fake_caps_report())
        with self.assertRaises(vms.VmError):
            vms.create_vm(base_spec(), runner=runner,
                          caps_report=fake_caps_report())

    def test_create_vm_oversize_refused(self):
        spec = base_spec(memory_mib=999999)
        with self.assertRaises(vms.VmError):
            vms.create_vm(spec, runner=ok_runner(),
                          caps_report=fake_caps_report())
        ok = vms.create_vm(
            spec, runner=self._vm_runner(),
            caps_report=fake_caps_report(),
            confirm_oversize=True)
        self.assertEqual(ok["created"], "testvm")

    def test_create_vm_existing_disk_refused(self):
        mdir = self.data / "machines" / "testvm"
        mdir.mkdir(parents=True)
        (mdir / "testvm.img").write_bytes(b"x")
        with self.assertRaises(vms.VmError):
            vms.create_vm(base_spec(),
                          runner=ok_runner(),
                          caps_report=fake_caps_report())

    def test_uefi_without_firmware_refused(self):
        with self.assertRaises(vms.VmError):
            vms.create_vm(base_spec(firmware="uefi"),
                          runner=ok_runner(),
                          caps_report=fake_caps_report())

    def test_lifecycle_argv(self):
        runner = fake_runner(
            *[(0, "ok", "")] * 6)
        self.assertTrue(vms.start("vm1",
                                  runner=runner)["ok"])
        self.assertTrue(vms.pause("vm1",
                                  runner=runner)["ok"])
        self.assertTrue(vms.resume("vm1",
                                   runner=runner)["ok"])
        self.assertTrue(vms.shutdown(
            "vm1", runner=runner)["ok"])
        self.assertTrue(vms.reboot("vm1",
                                   runner=runner)["ok"])
        self.assertTrue(vms.poweroff(
            "vm1", runner=runner)["ok"])
        verbs = [c[3] for c in runner.calls]
        self.assertEqual(verbs, ["start", "suspend",
                                 "resume", "shutdown",
                                 "reboot", "destroy"])

    def test_lifecycle_failure_surfaces(self):
        runner = fake_runner((1, "", "domain busy"))
        with self.assertRaises(vms.VmError):
            vms.start("vm1", runner=runner)

    def test_delete_requires_confirm_and_retains_disk(self):
        runner = self._vm_runner()
        created = vms.create_vm(
            base_spec(), runner=runner,
            caps_report=fake_caps_report())
        disk = Path(created["disk_path"])
        self.assertTrue(disk.is_file())
        with self.assertRaises(vms.VmError):
            vms.delete_vm("testvm", runner=runner)
        runner2 = fake_runner((0, "", ""), (0, "", ""))
        result = vms.delete_vm("testvm", confirm=True,
                               runner=runner2)
        self.assertFalse(result["disks_removed"])
        self.assertTrue(result["retained_disk"])
        self.assertTrue(Path(result["retained_disk"])
                        .is_file())
        self.assertFalse(
            (self.data / "machines" / "testvm").exists())

    def test_parse_virsh_list(self):
        rows = vms.parse_virsh_list(
            " Id   Name   State\n"
            "----------------------\n"
            " 2    web    running\n"
            " -    db     shut off\n")
        self.assertEqual(rows[0]["name"], "web")
        self.assertEqual(rows[0]["state"], "running")
        self.assertEqual(rows[1]["name"], "db")
        self.assertEqual(rows[1]["state"], "shut off")

    def test_snapshots_fake(self):
        runner = fake_runner(
            (0, "snapshot created", ""),
            (0, " Name   State\n"
                "------------------\n"
                " snap1  shutoff\n", ""),
            (0, "", ""),
            (0, "", ""))
        created = vms.snapshot_create("vm1", "snap1",
                                      runner=runner)
        self.assertEqual(created["snapshot"], "snap1")
        listing = vms.snapshot_list("vm1",
                                    runner=runner)
        self.assertEqual(listing["snapshots"][0]
                         ["name"], "snap1")
        reverted = vms.snapshot_revert(
            "vm1", "snap1", runner=runner)
        self.assertEqual(reverted["reverted_to"],
                         "snap1")
        with self.assertRaises(vms.VmError):
            vms.snapshot_delete("vm1", "snap1",
                                runner=runner)
        deleted = vms.snapshot_delete(
            "vm1", "snap1", confirm=True,
            runner=runner)
        self.assertTrue(deleted["ok"])

    def test_import_xml(self):
        src = self.dir / "ext.xml"
        src.write_text(
            "<domain type='kvm'><name>extvm</name>"
            "<vcpu>1</vcpu><memory unit='MiB'>1024"
            "</memory></domain>")
        runner = fake_runner((0, "defined", ""))
        result = vms.import_xml(str(src),
                                runner=runner)
        self.assertEqual(result["imported"], "extvm")
        spec = vms.load_spec("extvm")
        self.assertEqual(spec["memory_mib"], 1024)
        bad = self.dir / "bad.xml"
        bad.write_text("<notadomain/>")
        with self.assertRaises(vms.VmError):
            vms.import_xml(str(bad))


class DiskTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def _touching_runner(self):
        calls = []

        def runner(argv, timeout):
            calls.append(list(argv))
            for token in argv:
                if any(token.endswith(ext) for ext in
                       (".img", ".qcow2", ".vmdk",
                        ".vhdx", ".vhd", ".vdi")):
                    Path(token).parent.mkdir(
                        parents=True, exist_ok=True)
                    Path(token).touch(exist_ok=True)
            return (0, "ok", "")
        runner.calls = calls
        return runner

    def test_create_disk_argv_and_refuse_overwrite(self):
        target = self.dir / "d.qcow2"
        runner = self._touching_runner()
        made = disks.create_disk(str(target), 10,
                                 runner=runner)
        self.assertTrue(made["created"])
        argv = runner.calls[0]
        self.assertIn("create", argv)
        self.assertIn("-f", argv)
        runner2 = self._touching_runner()
        with self.assertRaises(disks.DiskError):
            disks.create_disk(str(target), 10,
                              runner=runner2)

    def test_create_disk_bad_format_size(self):
        with self.assertRaises(disks.DiskError):
            disks.create_disk(str(self.dir / "x.qcow2"),
                              10, fmt="zip",
                              runner=ok_runner())
        with self.assertRaises(disks.DiskError):
            disks.create_disk(str(self.dir / "x.qcow2"),
                              0, runner=ok_runner())

    def test_disk_info_json(self):
        target = self.dir / "d.qcow2"
        target.write_bytes(b"1234")
        payload = json.dumps(
            {"format": "qcow2", "virtual-size": 1000})
        info = disks.disk_info(
            str(target),
            runner=fake_runner((0, payload, "")))
        self.assertEqual(info["info"]["format"],
                         "qcow2")
        self.assertEqual(info["size_bytes"], 4)

    def test_resize_requires_confirm(self):
        target = self.dir / "d.qcow2"
        target.write_bytes(b"x")
        with self.assertRaises(disks.DiskError):
            disks.resize_disk(str(target), 30)
        done = disks.resize_disk(
            str(target), 30, confirm=True,
            runner=ok_runner())
        self.assertTrue(done["resized"])

    def test_convert_refuses_overwrite(self):
        src = self.dir / "a.qcow2"
        dst = self.dir / "b.qcow2"
        src.write_bytes(b"x")
        dst.write_bytes(b"y")
        with self.assertRaises(disks.DiskError):
            disks.convert_disk(str(src), str(dst),
                               runner=ok_runner())

    def test_check_disk_rc(self):
        target = self.dir / "d.qcow2"
        target.write_bytes(b"x")
        good = disks.check_disk(
            str(target),
            runner=fake_runner((0, "No errors", "")))
        self.assertTrue(good["ok"])
        bad = disks.check_disk(
            str(target),
            runner=fake_runner((1, "corrupt", "")))
        self.assertFalse(bad["ok"])

    def test_supported_formats_from_tool(self):
        runner = fake_runner(
            (0, "Supported drivers: qcow2 raw vmdk", ""))
        result = disks.supported_formats(runner=runner)
        self.assertIn("qcow2", result["formats"])
        self.assertIn("vmdk", result["formats"])


class ContainerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        os.environ["DAYO_VIRT_DATA"] = str(
            self.dir / "data")

    def test_detect_runtime(self):
        only_podman = _ct.detect_runtime(
            which_fn=lambda t: "/x/podman"
            if t == "podman" else None)
        self.assertEqual(only_podman["runtime"],
                         "podman")
        both = _ct.detect_runtime(
            which_fn=lambda t: "/x/" + t)
        self.assertEqual(both["runtime"], "podman")
        docker_pref = _ct.detect_runtime(
            which_fn=lambda t: "/x/" + t,
            preference="docker")
        self.assertEqual(docker_pref["runtime"],
                         "docker")
        none = _ct.detect_runtime(
            which_fn=lambda t: None)
        self.assertIsNone(none["runtime"])

    def test_build_run_argv(self):
        spec = {"name": "web", "image": "nginx",
                "env": {"A": "1"},
                "volumes": [{"host": "~/site",
                             "container": "/srv",
                             "readonly": True}],
                "network": "none",
                "publish": [{"host_port": 8080,
                             "container_port": 80}],
                "memory": "512m"}
        argv = _ct.build_run_argv("podman", spec)
        self.assertEqual(argv[:2], ["podman", "run"])
        self.assertIn("-d", argv)
        self.assertIn("--name", argv)
        self.assertIn("A=1", argv)
        self.assertIn("--network", argv)
        self.assertTrue(any(a.endswith(":ro")
                            for a in argv))
        self.assertIn("8080:80", argv)
        self.assertIn("512m", argv)
        self.assertEqual(argv[-1], "nginx")

    def test_validate_volume_confinement(self):
        spec = {"name": "x", "image": "alpine",
                "volumes": [{"host": "/etc",
                             "container": "/etc"}]}
        with self.assertRaises(_ct.ContainerError):
            _ct.validate_spec(spec)

    def test_secret_env_gate(self):
        spec = {"name": "x", "image": "alpine",
                "env": {"API_TOKEN": "abc"}}
        self.assertEqual(_ct.secret_env_keys(spec),
                         ["API_TOKEN"])
        with self.assertRaises(_ct.ContainerError):
            _ct.create_container(spec,
                                 runner=ok_runner())
        made = _ct.create_container(
            spec, runner=ok_runner(),
            confirm_secrets=True)
        self.assertTrue(made["started"])

    def test_exposed_gate(self):
        spec = {"name": "x", "image": "alpine",
                "network": "host"}
        with self.assertRaises(_ct.ContainerError):
            _ct.create_container(spec,
                                 runner=ok_runner())
        spec2 = {"name": "y", "image": "alpine",
                 "publish": [{"host_port": 80,
                              "container_port": 80}]}
        with self.assertRaises(_ct.ContainerError):
            _ct.create_container(spec2,
                                 runner=ok_runner())

    def test_lifecycle_and_remove(self):
        runner = fake_runner(*[(0, "ok", "")] * 4)
        self.assertTrue(_ct.start_container(
            "web", runner=runner)["ok"])
        self.assertTrue(_ct.stop_container(
            "web", runner=runner)["ok"])
        _ct.save_spec({"name": "web",
                       "image": "nginx"})
        with self.assertRaises(_ct.ContainerError):
            _ct.remove_container("web",
                                 runner=runner)
        removed = _ct.remove_container(
            "web", confirm=True, runner=runner)
        self.assertTrue(removed["removed"])
        self.assertFalse(_ct._spec_path("web")
                         .is_file())

    def test_parse_ps_and_normalize(self):
        payload = json.dumps([
            {"Names": ["/web"], "Image": "nginx",
             "State": "running", "Status": "Up",
             "Ports": "80"},
            {"Names": ["db"], "Image": "postgres",
             "State": "exited"}])
        rows = _ct.parse_ps_json(payload)
        norm = _ct.normalize_ps(rows)
        self.assertEqual(norm[0]["name"], "web")
        self.assertEqual(norm[1]["state"], "exited")
        lines = _ct.parse_ps_json('{"a": 1}\n{"b": 2}')
        self.assertEqual(len(lines), 2)

    def test_rootless_detection(self):
        payload = json.dumps(
            {"host": {"security": {"rootless": True}}})
        runner = fake_runner((0, payload, ""))
        info = _ct.runtime_info(runner=runner)
        self.assertTrue(info["rootless"])

    def test_export_import_spec(self):
        _ct.save_spec({"name": "svc",
                       "image": "alpine"})
        exported = _ct.export_spec("svc")
        self.assertEqual(exported["spec"]["name"],
                         "svc")
        other = self.dir / "svc.json"
        other.write_text(json.dumps(
            {"name": "svc2", "image": "busybox"}))
        _ct.import_spec(str(other))
        with self.assertRaises(_ct.ContainerError):
            _ct.import_spec(str(other))


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        os.environ["DAYO_VIRT_DATA"] = str(
            self.dir / "data")

    @staticmethod
    def _inspect_payload(digest):
        return json.dumps([{
            "Id": "sha256:abc",
            "RepoDigests": [f"alpine@{digest}"],
            "Size": 3000000,
            "RootFS": {"Layers": ["l1", "l2"]},
            "Config": {"Entrypoint": ["/bin/sh"],
                       "Labels": {
                           "org.opencontainers.image.version": "3.19"}},
        }])

    def test_normalize_row(self):
        row = images.normalize_image_row(
            {"Repository": "alpine", "Tag": "3",
             "Id": "sha256:xyz123", "Digest": "sha256:d"})
        self.assertEqual(row["ref"], "alpine:3")

    def test_pull_records_and_verify(self):
        digest = "sha256:deadbeef"
        runner = fake_runner(
            (0, "pulled", ""),
            (0, self._inspect_payload(digest), ""))
        pulled = images.pull_image("alpine:3",
                                   runner=runner)
        self.assertEqual(pulled["digest"],
                         f"alpine@{digest}")
        runner2 = fake_runner(
            (0, self._inspect_payload(digest), ""))
        check = images.verify_image(
            "alpine:3", runner=runner2)
        self.assertTrue(check["verified"])
        runner3 = fake_runner(
            (0, self._inspect_payload("sha256:other"),
             ""))
        drift = images.verify_image("alpine:3",
                                    runner=runner3)
        self.assertFalse(drift["verified"])
        self.assertIn("DRIFT", drift["detail"])

    def test_verify_without_record(self):
        result = images.verify_image(
            "never/pulled:1", runner=ok_runner())
        self.assertFalse(result["verified"])
        self.assertIn("no pull record",
                      result["detail"])

    def test_inspect_warning_and_provenance(self):
        runner = fake_runner(
            (0, self._inspect_payload("sha256:x"), ""))
        info = images.inspect_image("alpine:3",
                                    runner=runner)
        self.assertIn("untrusted", info["warning"])
        self.assertIn(
            "org.opencontainers.image.version",
            info["provenance"])
        self.assertEqual(info["layer_count"], 2)

    def test_remove_requires_confirm(self):
        with self.assertRaises(images.ImageError):
            images.remove_image("alpine:3",
                                runner=ok_runner())
        done = images.remove_image(
            "alpine:3", confirm=True,
            runner=ok_runner())
        self.assertEqual(done["removed"], "alpine:3")

    def test_history_parse(self):
        payload = json.dumps([
            {"Id": "l1", "Size": 10,
             "CreatedBy": "base"},
            {"Id": "l2", "Size": 20,
             "CreatedBy": "copy"}])
        runner = fake_runner((0, payload, ""))
        hist = images.image_history("alpine:3",
                                    runner=runner)
        self.assertEqual(hist["count"], 2)


class SandboxTests(unittest.TestCase):
    def test_readonly_profile_argv(self):
        argv = sandbox.build_bwrap_argv(
            ["firefox"], profile="readonly-app")
        self.assertIn("--unshare-net", argv)
        self.assertIn("--ro-bind", argv)
        self.assertIn("--die-with-parent", argv)
        self.assertIn("--clearenv", argv)
        # home is never bound in this profile
        home = str(Path.home())
        self.assertNotIn(home, argv)

    def test_dev_project_requires_and_binds(self):
        with self.assertRaises(sandbox.SandboxError):
            sandbox.build_bwrap_argv(
                ["make"], profile="dev-project")
        argv = sandbox.build_bwrap_argv(
            ["make"], profile="dev-project",
            project_dir="/tmp/proj")
        self.assertIn("/tmp/proj", argv)
        self.assertNotIn("--unshare-net", argv)

    def test_disposable_tmpfs_home(self):
        argv = sandbox.build_bwrap_argv(
            ["true"], profile="disposable")
        self.assertIn("--tmpfs", argv)
        home_idx = argv.index(str(Path.home()))
        self.assertEqual(argv[home_idx - 1],
                         "--tmpfs")

    def test_env_scrub(self):
        os.environ["SSH_AUTH_SOCK"] = "/tmp/agent"
        try:
            env = sandbox.scrubbed_env()
        finally:
            os.environ.pop("SSH_AUTH_SOCK", None)
        self.assertNotIn("SSH_AUTH_SOCK", env)

    def test_extra_bind_confinement(self):
        with self.assertRaises(sandbox.SandboxError):
            sandbox.build_bwrap_argv(
                ["true"], profile="readonly-app",
                extra_binds=[{"host": "/etc",
                              "container": "/etc"}])

    def test_unknown_profile(self):
        with self.assertRaises(sandbox.SandboxError):
            sandbox.build_bwrap_argv(
                ["true"], profile="yolo")
        with self.assertRaises(
                sandbox.SandboxError):
            sandbox.launch(["true"], profile="yolo")

    def test_wine_profile_gated(self):
        import shutil as _sh
        if _sh.which("wine"):
            self.skipTest("wine present here")
        with self.assertRaises(sandbox.SandboxError):
            sandbox.launch(["winecfg"],
                           profile="wine-test")

    def test_firejail_argv(self):
        argv = sandbox.build_firejail_argv(
            ["xterm"], profile="readonly-app")
        self.assertIn("--net=none", argv)
        self.assertIn("--", argv)


class NetworkTests(unittest.TestCase):
    def test_nat_xml(self):
        xml = networks.build_network_xml("nat0",
                                         mode="nat")
        ET.fromstring(xml)
        self.assertIn('mode="nat"', xml)
        self.assertIn("<dhcp>", xml)

    def test_isolated_xml(self):
        xml = networks.build_network_xml(
            "iso0", mode="isolated")
        self.assertNotIn("<forward", xml)

    def test_bridged_needs_bridge(self):
        with self.assertRaises(networks.NetworkError):
            networks.build_network_xml("b0",
                                       mode="bridged")
        xml = networks.build_network_xml(
            "b0", mode="bridged", bridge="br0")
        self.assertIn('mode="bridge"', xml)
        self.assertIn('name="br0"', xml)

    def test_create_bridged_requires_confirm(self):
        with self.assertRaises(networks.NetworkError):
            networks.create_network(
                "b0", mode="bridged", bridge="br0",
                runner=ok_runner())

    def test_create_nat_fake(self):
        os.environ["DAYO_VIRT_DATA"] = str(
            Path(tempfile.mkdtemp()) / "data")
        runner = fake_runner((0, "defined", ""))
        made = networks.create_network(
            "nat0", mode="nat", runner=runner)
        self.assertEqual(made["mode"], "nat")
        self.assertTrue(Path(made["xml"]).is_file())

    def test_host_bridges_parse(self):
        payload = json.dumps([
            {"ifname": "eth0"},
            {"ifname": "br0",
             "linkinfo": {"info_kind": "bridge"}}])
        runner = fake_runner((0, payload, ""))
        result = networks.host_bridges(runner=runner)
        self.assertEqual(result["bridges"], ["br0"])


class MonitorTests(unittest.TestCase):
    def test_parse_domstats(self):
        text = (
            "Domain: 'alpha'\n"
            "    state=1\n"
            "    cpu.time=123456789\n"
            "    vcpu.count=2\n"
            "    balloon.current=2147483648\n"
            "    balloon.maximum=4294967296\n")
        rows = monitor.parse_domstats(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "alpha")
        self.assertEqual(rows[0]["vcpu_count"], 2)
        self.assertEqual(
            rows[0]["balloon_current_mib"], 2048)

    def test_vm_stats_unavailable_without_virsh(self):
        import shutil as _sh
        if _sh.which("virsh"):
            self.skipTest("virsh present here")
        result = monitor.vm_stats()
        self.assertFalse(result["available"])
        self.assertIn("vms", result)

    def test_container_stats_parse(self):
        payload = json.dumps([{
            "Name": "web", "CPUPerc": "1.5%",
            "MemUsage": "10MiB", "MemPerc": "0.5%",
            "PIDs": 3}])
        result = monitor.container_stats(
            runner=fake_runner((0, payload, "")))
        self.assertTrue(result["available"])
        self.assertEqual(
            result["containers"][0]["name"], "web")

    def test_host_snapshot_real(self):
        snap = monitor.host_snapshot()
        self.assertIn(snap["source"],
                      ("dayo-diagnostics", "/proc"))
        self.assertIsNotNone(snap["mem_total_mib"])


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        os.environ["DAYO_VIRT_DATA"] = str(
            self.dir / "data")
        self.proj = self.dir / "vmproj"
        (self.proj / "src").mkdir(parents=True)

    def _make_vm(self, disk_bytes=b"x" * 1000):
        mdir = _cfg.machines_dir() / "bmvm"
        mdir.mkdir(parents=True)
        disk = mdir / "bmvm.img"
        disk.write_bytes(disk_bytes)
        spec = {"format": "dayo-vm", "version": 1,
                "name": "bmvm", "guest_id": "debian",
                "vcpus": 1, "memory_mib": 1024,
                "firmware": "bios",
                "network_mode": "nat",
                "display": "spice",
                "disk_format": "qcow2",
                "disk_path": str(disk)}
        (mdir / "vm.json").write_text(
            json.dumps(spec))
        (mdir / "domain.xml").write_text("<domain/>")
        return spec

    def test_backup_vm_verify_and_overwrite_refusal(self):
        self._make_vm()
        dest = self.dir / "backup1"
        result = backup.backup_vm("bmvm", str(dest))
        self.assertTrue((dest
                         / "dayo-virt-backup.json")
                        .is_file())
        check = backup.verify_backup(str(dest))
        self.assertTrue(check["verified"], check)
        with self.assertRaises(
                backup.BackupVirtError):
            backup.backup_vm("bmvm", str(dest))

    def test_backup_vm_with_disk_hashes(self):
        self._make_vm(b"z" * 5000)
        dest = self.dir / "backup2"
        result = backup.backup_vm(
            "bmvm", str(dest), include_disk=True)
        self.assertIn("bmvm.img", result["files"])
        self.assertEqual(result["disk_size_bytes"],
                         5000)
        self.assertTrue(
            backup.verify_backup(str(dest))
            ["verified"])

    def test_backup_vm_large_needs_confirm(self):
        spec = self._make_vm()
        disk = Path(spec["disk_path"])
        with disk.open("r+b") as fh:
            fh.truncate(2 * 1024 ** 3)
        with self.assertRaises(
                backup.BackupVirtError):
            backup.backup_vm(
                "bmvm", str(self.dir / "backup3"),
                include_disk=True)

    def test_backup_container(self):
        _ct.save_spec({"name": "svc",
                       "image": "alpine"})
        dest = self.dir / "ctbackup"
        result = backup.backup_container(
            "svc", str(dest))
        self.assertEqual(result["kind"],
                         "container")
        self.assertTrue(
            backup.verify_backup(str(dest))
            ["verified"])

    def test_restore_plan(self):
        self._make_vm()
        dest = self.dir / "backup4"
        backup.backup_vm("bmvm", str(dest))
        plan = backup.restore_vm_plan(str(dest))
        self.assertTrue(plan["verified"])
        self.assertTrue(any("define" in step
                            for step in plan["plan"]))


class StudioEnvTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.proj = self.dir / "myapp"
        (self.proj / "src").mkdir(parents=True)
        (self.proj / "dayo.json").write_text(
            json.dumps({"name": "My App",
                        "app_id": "org.example.App"}))

    def test_containerfile_content(self):
        text = studioenv.containerfile("My App")
        self.assertIn("FROM debian:13-slim", text)
        self.assertIn("python3-pyqt6", text)
        self.assertIn("podman build", text)

    def test_spec_has_no_secrets(self):
        spec = studioenv.build_env_spec(self.proj)
        self.assertEqual(spec["project_name"],
                         "My App")
        blob = json.dumps(spec).lower()
        self.assertNotIn("password", blob)
        self.assertNotIn("token", blob)

    def test_export_writes_and_gates(self):
        result = studioenv.export_to_project(
            self.proj)
        self.assertEqual(len(result["written"]), 2)
        self.assertTrue(
            (self.proj / "dev-env"
             / "Containerfile").is_file())
        with self.assertRaises(
                studioenv.StudioEnvError):
            studioenv.export_to_project(self.proj)
        studioenv.export_to_project(
            self.proj, overwrite=True)

    def test_export_refuses_random_dir(self):
        random_dir = self.dir / "random"
        random_dir.mkdir()
        with self.assertRaises(
                studioenv.StudioEnvError):
            studioenv.export_to_project(random_dir)


class AiAssistTests(unittest.TestCase):
    def test_explain_errors(self):
        libvirt = aiassist.explain_error(
            "error: failed to connect to the "
            "hypervisor")
        self.assertTrue(libvirt["matched"])
        kvm = aiassist.explain_error(
            "Permission denied /dev/kvm")
        self.assertTrue(kvm["matched"])
        image = aiassist.explain_error(
            "manifest unknown: repository does not "
            "exist")
        self.assertTrue(image["matched"])

    def test_recommend_resources_fake_caps(self):
        report = fake_caps_report()
        rec = aiassist.recommend_resources(
            "windows", caps_report=report)
        self.assertEqual(rec["guest"], "windows")
        self.assertLessEqual(
            rec["suggested"]["vcpus"],
            rec["safe_vcpus_on_this_host"])
        self.assertTrue(rec["notes"])

    def test_generate_container_config(self):
        result = aiassist.generate_container_config(
            "docker.io/library/alpine:3", "demo")
        self.assertEqual(result["spec"]["name"],
                         "demo")
        self.assertIn("alpine", result["spec_json"])
        self.assertIn("--name",
                      result["run_argv_preview"])

    def test_network_and_sandbox_explain(self):
        hints = aiassist.network_troubleshooting(
            "isolated")
        self.assertTrue(any("Isolated" in ln
                            for ln in hints["checklist"]))
        expl = aiassist.explain_sandbox_profile(
            "readonly-app")
        self.assertTrue(any("Network" in ln
                            for ln in expl["facts"]))

    def test_llm_requires_consent(self):
        result = aiassist.explain_with_ai("anything")
        self.assertFalse(result["available"])
        self.assertIn("opt-in", result["detail"])


class EngineTests(unittest.TestCase):
    def test_capability_report(self):
        report = engine.capability_report()
        self.assertIn("verdicts", report)
        self.assertFalse(report["vm_ready"])

    def test_machines_overview_empty(self):
        os.environ["DAYO_VIRT_DATA"] = str(
            Path(tempfile.mkdtemp()) / "data")
        runner = fake_runner((1, "", "no libvirt"))
        overview = engine.machines_overview(
            runner=runner)
        self.assertEqual(overview["machines"], [])
        self.assertIn("libvirt_error",
                      overview)

    def test_intents_read_only(self):
        self.assertEqual(
            engine.handle_intent("list guests")
            ["intent"], "list_guests")
        sb = engine.handle_intent(
            "sandbox profiles")
        self.assertEqual(sb["intent"],
                         "sandbox_profiles")
        self.assertIn("disposable", sb["profiles"])
        unknown = engine.handle_intent("launch x")
        self.assertEqual(unknown["intent"],
                         "unknown")
        self.assertFalse(unknown["executed"])
        rec = engine.handle_intent(
            "recommend resources for windows")
        self.assertEqual(rec["intent"],
                         "recommend_resources")
        self.assertFalse(rec["executed"])


class ConfigAuditTests(unittest.TestCase):
    def test_state_roundtrip(self):
        path = Path(tempfile.mkdtemp()) / "virtual.json"
        state = _cfg.load_state(path)
        self.assertEqual(state["virsh_uri"],
                         "qemu:///session")
        state["default_network"] = "isolated"
        _cfg.save_state(state, path)
        self.assertEqual(
            _cfg.load_state(path)["default_network"],
            "isolated")

    def test_audit_scrubs(self):
        audit.record("x.test", "api_key=zzz999",
                     api_key="leaked-value")
        blob = json.dumps(audit.read(3))
        self.assertNotIn("zzz999", blob)
        self.assertNotIn("leaked-value", blob)


class ShippedFileTests(unittest.TestCase):
    def test_cli_gui_compile_and_exec(self):
        for name in ("dayo-virt",
                     "dayo-virtualization-center"):
            path = PKG / "usr/bin" / name
            self.assertTrue(path.is_file(), name)
            compile(path.read_text(), name, "exec")
            self.assertTrue(os.access(path, os.X_OK))

    def test_desktop_entry_consistent(self):
        desktop = (PKG / "usr/share/applications"
                   / "org.dayostudio"
                   ".VirtualizationCenter.desktop") \
            .read_text()
        self.assertIn(
            "Exec=dayo-virtualization-center\n",
            desktop)
        icon = PKG / "usr/share/icons/hicolor" \
            / "scalable/apps" \
            / "org.dayostudio" \
            ".VirtualizationCenter.svg"
        self.assertTrue(icon.is_file())

    def test_debian_install_and_control(self):
        install = (PKG / "debian/install") \
            .read_text()
        for line in install.splitlines():
            line = line.strip()
            if line:
                src = line.split()[0]
                self.assertNotIn("*", src)
                self.assertTrue((PKG / src).exists(),
                                src)
        control = (PKG / "debian/control") \
            .read_text()
        self.assertIn("dayoos-diagnostics", control)
        self.assertIn("dayoos-backup", control)
        self.assertIn("podman", control)
        self.assertIn("bubblewrap", control)
        self.assertIn("qemu-system-x86", control)

    def test_docs_present(self):
        docs = PKG / "usr/share/doc/dayoos-virtual"
        for name in ("README.md",
                     "SETUP-HARDWARE.md",
                     "VIRTUAL-MACHINES.md",
                     "GUEST-SYSTEMS.md",
                     "CONTAINERS.md", "IMAGES.md",
                     "SANDBOX.md", "NETWORKS.md",
                     "STORAGE.md", "SECURITY.md",
                     "TROUBLESHOOTING.md",
                     "KNOWN-LIMITATIONS.md"):
            self.assertTrue((docs / name).is_file(),
                            name)


if __name__ == "__main__":
    unittest.main()
