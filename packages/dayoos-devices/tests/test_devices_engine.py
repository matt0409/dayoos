"""Tests for the Dayo Device Manager engine.

Detection is exercised against synthetic sysfs/proc trees (the sandbox
is a container with no PCI/USB hardware) plus stub executables for
nmcli/pactl/bluetoothctl/smartctl/glxinfo/apt-cache/dpkg-query/lpstat/
scanimage/lspci. No test claims real-hardware evidence.
"""

import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "usr" / "lib" / "python3" / "dist-packages"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dayoos-appcenter"
                       / "usr" / "lib" / "python3" / "dist-packages"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dayoos-compat"
                       / "usr" / "lib" / "python3" / "dist-packages"))

from dayo_devices import engine as dev  # noqa: E402


def stub(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("#!/usr/bin/env python3\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


NMCLI = '''
import sys
args = sys.argv[1:]
if args[:2] == ["radio", "wifi"]:
    print("enabled")
elif "device" in args and "status" in args:
    print("eth0:ethernet:connected:Wired connection 1")
    print("wlan0:wifi:disconnected:")
    print("lo:loopback:connected (externally):lo")
else:
    print("stub nmcli unhandled", args, file=sys.stderr); sys.exit(2)
'''

PACTL = '''
import sys
args = sys.argv[1:]
if args[:2] == ["list", "short"] and args[2] == "sinks":
    print("51\\talsa_output.pci-0000_00_1f.3.analog-stereo\\tmodule-alsa-card\\t44100\\tRUNNING")
    print("52\\talsa_output.usb.focusrite\\tmodule-alsa-card\\t48000\\tIDLE")
elif args[:2] == ["list", "short"] and args[2] == "sources":
    print("60\\talsa_input.pci-0000_00_1f.3.mic\\tmodule-alsa-card\\t44100\\tRUNNING")
elif args[:1] == ["get-default-sink"]:
    print("alsa_output.pci-0000_00_1f.3.analog-stereo")
elif args[:1] == ["get-default-source"]:
    print("alsa_input.pci-0000_00_1f.3.mic")
elif args[:1] in (["set-default-sink"], ["set-default-source"],
                  ["set-sink-volume"], ["set-sink-mute"]):
    print("ok")
else:
    print("stub pactl unhandled", args, file=sys.stderr); sys.exit(2)
'''

BLUETOOTHCTL = '''
import sys
args = sys.argv[1:]
if args == ["show"]:
    print("Controller 00:11:22:33:44:55 (public)")
    print("\\tName: dayo-host")
    print("\\tPowered: yes")
    print("\\tDiscoverable: no")
elif args == ["devices"]:
    print("Device AA:BB:CC:DD:EE:FF My Keyboard")
elif args[:2] == ["power", "on"]:
    print("Changing power on succeeded")
elif args[:2] == ["power", "off"]:
    print("Changing power off succeeded")
elif "scan" in args:
    print("[NEW] Device 11:22:33:44:55:66 USB Headset")
else:
    print("stub bluetoothctl unhandled", args, file=sys.stderr); sys.exit(2)
'''

SMARTCTL = '''
import sys, json
args = sys.argv[1:]
dev = args[-1]
if "nvme" in dev:
    print(json.dumps({
        "smart_status": {"passed": True},
        "nvme_smart_health_information_log": {
            "temperature": 41, "power_on_hours": 9000, "percentage_used": 3}}))
else:
    print(json.dumps({
        "smart_status": {"passed": True},
        "ata_smart_attributes": {"table": [
            {"id": 9, "name": "Power_On_Hours", "raw": {"value": 12000}},
            {"id": 194, "name": "Temperature_Celsius", "raw": {"value": 38}}]}}))
'''

GLXINFO = '''
print("name of display: :0")
print("OpenGL vendor string: NVIDIA Corporation")
print("OpenGL renderer string: NVIDIA GeForce RTX 4070/PCIe/SSE2")
print("OpenGL version string: 4.6.0 NVIDIA 550.54")
'''

APT_CACHE = '''
import sys
args = sys.argv[1:]
if args[:1] == ["search"]:
    print("nvidia-driver-550")
    print("nvidia-driver-535")
elif args[:1] == ["policy"]:
    print(f"{args[1]}:")
    print("  Candidate: 550.54.15-0ubuntu1")
else:
    print("stub apt-cache unhandled", args, file=sys.stderr); sys.exit(2)
'''

DPKG_QUERY = '''
pkgs = [
    ("nvidia-driver-550", "install ok installed", "550.54.15-0ubuntu1"),
    ("firmware-iwlwifi", "install ok installed", "2024.10"),
    ("curl", "install ok installed", "8.5"),
]
for name, status, version in pkgs:
    print(f"{name}\\t{status}\\t{version}")
'''

DMESG = '''
print("[  1.234] pci 0000:00:02.0: firmware: failed to load iwlwifi-x.ucode (-2)")
print("[  2.000] EXT4-fs (sda1): mounted filesystem")
'''

PW_RECORD = '''
import sys
path = sys.argv[-1]
with open(path, "wb") as fh:
    fh.write(b"RIFF" + b"\\x00" * 3000)
'''


class DevicesTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-devices-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.sysfs = self.tmp / "sys"
        self.proc = self.tmp / "proc"
        self.devroot = self.tmp / "dev"
        self.stub_dir = self.tmp / "bin"
        self.data_home = self.tmp / "xdg-data"
        for d in (self.sysfs, self.proc, self.devroot, self.stub_dir,
                  self.data_home):
            d.mkdir(parents=True, exist_ok=True)
        self._old = {k: os.environ.get(k) for k in
                     ("PATH", "DAYO_SYSFS", "DAYO_PROC", "DAYO_DEV",
                      "XDG_DATA_HOME")}
        os.environ.update({
            "DAYO_SYSFS": str(self.sysfs), "DAYO_PROC": str(self.proc),
            "DAYO_DEV": str(self.devroot),
            "XDG_DATA_HOME": str(self.data_home),
        })
        self.addCleanup(self._restore)
        for name, body in (
                ("nmcli", NMCLI), ("pactl", PACTL),
                ("bluetoothctl", BLUETOOTHCTL), ("smartctl", SMARTCTL),
                ("glxinfo", GLXINFO), ("apt-cache", APT_CACHE),
                ("dpkg-query", DPKG_QUERY), ("dmesg", DMESG),
                ("pw-record", PW_RECORD),
                ("pw-play", "import sys; sys.exit(0)\n")):
            stub(self.stub_dir, name, body)
        stub(self.stub_dir, "lpstat",
             "import sys\n"
             "args=sys.argv[1:]\n"
             "if args==['-p']:\n"
             "    print('printer OfficeJet idle, accepting jobs')\n"
             "elif args==['-d']:\n"
             "    print('system default destination: OfficeJet')\n")
        stub(self.stub_dir, "scanimage",
             "import sys\n"
             "if sys.argv[1:]==['-L']:\n"
             "    print('device `epson2:libusb:001:003\\' is a Epson Scan')\n")
        os.environ["PATH"] = f"{self.stub_dir}:{self._old.get('PATH', '')}"
        self._driver_targets = self.sysfs / "bus" / "pci" / "drivers"
        self._driver_targets.mkdir(parents=True, exist_ok=True)
        self._build_tree()

    def _restore(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _w(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def _driver_link(self, holder, driver):
        target = self.sysfs / "bus" / "pci" / "drivers" / driver
        target.mkdir(parents=True, exist_ok=True)
        holder.mkdir(parents=True, exist_ok=True)
        link = holder / "driver"
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(target, target_is_directory=True)

    def _pci(self, slot, vendor, device, klass, driver=None):
        base = self.sysfs / "bus" / "pci" / "devices" / slot
        self._w(base / "vendor", vendor)
        self._w(base / "device", device)
        self._w(base / "class", klass)
        self._w(base / "subsystem_vendor", vendor)
        self._w(base / "subsystem_device", device)
        if driver:
            self._driver_link(base, driver)
        return base

    def _build_tree(self):
        s, p = self.sysfs, self.proc
        # PCI: NVIDIA GPU (proprietary driver), Intel wifi (driver bound),
        # AMD GPU (no driver -> firmware candidate), host bridge.
        self._pci("0000:01:00.0", "0x10de", "0x2684", "0x030200", "nvidia")
        self._pci("0000:00:14.3", "0x8086", "0x51f0", "0x028000", "iwlwifi")
        self._pci("0000:04:00.0", "0x1002", "0x73df", "0x030000")
        self._pci("0000:00:00.0", "0x8086", "0xa715", "0x060000")
        # DRM output
        self._w(s / "class/drm/card0-HDMI-A-1/status", "connected")
        self._w(s / "class/drm/card0-HDMI-A-1/modes", "1920x1080\n1280x720\n")
        # Network
        eth = s / "class/net/eth0"
        self._w(eth / "address", "aa:bb:cc:dd:ee:ff")
        self._w(eth / "operstate", "up")
        self._w(eth / "mtu", "1500")
        self._w(eth / "speed", "1000")
        self._driver_link(eth / "device", "e1000e")
        wlan = s / "class/net/wlan0"
        self._w(wlan / "address", "aa:bb:cc:dd:ee:01")
        self._w(wlan / "operstate", "down")
        self._w(wlan / "mtu", "1500")
        (wlan / "phy80211").mkdir(parents=True)
        self._driver_link(wlan / "device", "iwlwifi")
        # Block devices
        for name, model, sectors, rota, rem in (
                ("sda", "Samsung SSD 870", "1953525168", "0", "0"),
                ("nvme0n1", "WD Black SN850", "1953525168", "0", "0"),
                ("sdb", "Kingston DataTraveler", "60407808", "0", "1")):
            b = s / "block" / name
            self._w(b / "size", sectors)
            self._w(b / "removable", rem)
            self._w(b / "queue/logical_block_size", "512")
            self._w(b / "queue/rotational", rota)
            self._w(b / "device/model", model)
            self._w(b / "device/vendor", "ATA")
        # USB mouse with bound driver + unknown hub
        usb = s / "bus/usb/devices/1-1"
        self._w(usb / "idVendor", "046d")
        self._w(usb / "idProduct", "c52b")
        self._w(usb / "manufacturer", "Logitech")
        self._w(usb / "product", "USB Receiver")
        self._w(usb / "speed", "12")
        self._w(usb / "bDeviceClass", "00")
        self._driver_link(usb / "1-1:1.0", "usbhid")
        hub = s / "bus/usb/devices/1-0:1.0"
        self._w(hub / "idVendor", "1d6b")
        self._w(hub / "idProduct", "0002")
        # Misc classes
        (s / "class/bluetooth/hci0").mkdir(parents=True)
        self._w(s / "class/video4linux/video0/name", "HD Webcam")
        bat = s / "class/power_supply/BAT0"
        self._w(bat / "type", "Battery")
        self._w(bat / "capacity", "82")
        self._w(bat / "status", "Discharging")
        self._w(bat / "present", "1")
        self._w(bat / "energy_full", "50000")
        self._w(bat / "energy_full_design", "60000")
        self._w(bat / "cycle_count", "210")
        hw = s / "class/hwmon/hwmon0"
        self._w(hw / "name", "coretemp")
        self._w(hw / "temp1_input", "55000")
        self._w(hw / "temp1_label", "Core 0")
        self._w(hw / "fan1_input", "1200")
        # proc
        self._w(p / "sys/kernel/osrelease", "6.12.0-test")
        self._w(p / "cpuinfo",
                "processor\t: 0\nmodel name\t: Intel Core i7-12700H\n"
                "cpu cores\t: 14\n\nprocessor\t: 1\n"
                "model name\t: Intel Core i7-12700H\ncpu cores\t: 14\n")
        self._w(p / "meminfo",
                "MemTotal:       16384000 kB\nMemAvailable:    8192000 kB\n"
                "SwapTotal:       2097148 kB\nSwapFree:        2097148 kB\n")
        self._w(p / "modules", "nvidia 123 0\namdgpu 456 2\n")
        self._w(p / "mounts",
                f"{self.devroot}/sda1 / ext4 rw 0 0\n"
                f"{self.devroot}/sdb1 /media/usb vfat rw 0 0\n")
        self._w(p / "asound/cards", "0 [PCH            ]: HDA-Intel\n")
        self._w(p / "bus/input/devices",
                'I: Bus=0003\nN: Name="Logitech USB Mouse"\n'
                'H: Handlers=mouse0 event2\nP: Phys=usb-1/input0\n\n'
                'I: Bus=0019\nN: Name="AT Translated Set 2 keyboard"\n'
                'H: Handlers=kbd event3\nP: Phys=isa0060/serio0/input0\n\n'
                'I: Bus=0019\nN: Name="SynPS/2 Synaptics TouchPad"\n'
                'H: Handlers=mouse1 event4\nP: Phys=isa0060/serio1/input0\n')


class PciGraphicsTests(DevicesTestCase):
    def test_pci_and_gpu_classification(self):
        devices = {d["slot"]: d for d in dev.pci_devices()}
        nv = devices["0000:01:00.0"]
        self.assertEqual(nv["vendor"], "NVIDIA")
        self.assertEqual(nv["category"], "Display controller")
        self.assertEqual(nv["driver"], "nvidia")
        gpus = {g["slot"]: g for g in dev.gpus()}
        self.assertEqual(gpus["0000:01:00.0"]["gpu_vendor"], "nvidia")
        self.assertEqual(gpus["0000:04:00.0"]["gpu_vendor"], "amd")
        self.assertEqual(gpus["0000:01:00.0"]["renderers"]["renderer"],
                         "NVIDIA GeForce RTX 4070/PCIe/SSE2")
        outputs = gpus["0000:01:00.0"]["outputs"]
        self.assertTrue(outputs[0]["connected"])
        self.assertEqual(outputs[0]["current_mode"], "1920x1080")

    def test_nvidia_options(self):
        info = dev.nvidia_driver_options()
        self.assertTrue(info["present"])
        self.assertEqual(info["active_driver"], "nvidia")
        self.assertEqual(info["driver_kind"], "proprietary (nvidia)")
        pkgs = {o["package"] for o in info["options"]}
        self.assertIn("nvidia-driver-550", pkgs)
        self.assertEqual(info["installed_packages"]["nvidia-driver-550"],
                         "550.54.15-0ubuntu1")

    def test_recovery_instructions(self):
        text = dev.graphics_recovery_instructions()
        self.assertIn("nomodeset", text)
        self.assertIn("never installs Windows drivers", text)


class CompatTests(DevicesTestCase):
    def test_live_inference(self):
        bound = dev.compat_status("pci", "8086:51f0", "iwlwifi")
        self.assertEqual(bound["status"], dev.STATUS_SUPPORTED)
        self.assertEqual(bound["source"], "live detection")
        unbound = dev.compat_status("pci", "1002:73df", None)
        self.assertEqual(unbound["status"], dev.STATUS_NOT_TESTED)

    def test_record_requires_evidence_and_overrides(self):
        with self.assertRaises(dev.DeviceError):
            dev.record_compat("pci", "1002:73df", dev.STATUS_FULLY, "short")
        with self.assertRaises(dev.DeviceError):
            dev.record_compat("pci", "1002:73df", dev.STATUS_SUPPORTED, "")
        out = dev.record_compat(
            "pci", "1002:73df", dev.STATUS_SUPPORTED,
            "Booted live ISO in QEMU and in a physical laptop; display at "
            "native resolution with amdgpu driver bound, GL renderer OK.")
        self.assertEqual(out["status"], dev.STATUS_SUPPORTED)
        status = dev.compat_status("pci", "1002:73df", None)
        self.assertEqual(status["status"], dev.STATUS_SUPPORTED)
        self.assertEqual(status["source"], "compatibility database")


class SystemTests(DevicesTestCase):
    def test_cpu_memory_modules(self):
        cpu = dev.cpu_info()
        self.assertEqual(cpu["model"], "Intel Core i7-12700H")
        self.assertEqual(cpu["logical_cpus"], 2)
        self.assertEqual(cpu["cores"], 14)
        mem = dev.memory_info()
        self.assertEqual(mem["total_bytes"], 16384000 * 1024)
        mods = {m["name"]: m for m in dev.kernel_modules()}
        self.assertEqual(mods["amdgpu"]["used_by_count"], 2)

    def test_storage_and_smart(self):
        storage = {d["name"]: d for d in dev.storage_devices()}
        self.assertEqual(storage["sda"]["size_bytes"], 1953525168 * 512)
        self.assertTrue(storage["sdb"]["removable"])
        mounts = [m["mountpoint"] for m in storage["sda"]["mounted"]]
        self.assertIn("/", mounts)
        nvme = storage["nvme0n1"]["smart"]
        self.assertTrue(nvme["available"])
        self.assertEqual(nvme["temperature_c"], 41)
        sata = storage["sda"]["smart"]
        self.assertEqual(sata["temperature_c"], 38)

    def test_battery_and_sensors(self):
        bats = dev.batteries()
        self.assertEqual(bats[0]["health_percent"], 83.3)
        self.assertEqual(bats[0]["capacity_percent"], 82)
        sensors = dev.sensors()
        temps = [s for s in sensors if "temperature_c" in s]
        self.assertEqual(temps[0]["temperature_c"], 55.0)


class NetworkTests(DevicesTestCase):
    def test_interfaces_and_wifi(self):
        ifaces = {i["name"]: i for i in dev.network_interfaces()}
        self.assertEqual(ifaces["eth0"]["driver"], "e1000e")
        self.assertEqual(ifaces["eth0"]["speed_mbps"], 1000)
        self.assertEqual(ifaces["eth0"]["nmcli_state"], "connected")
        self.assertEqual(ifaces["wlan0"]["kind"], "wireless")
        self.assertEqual(ifaces["wlan0"]["driver"], "iwlwifi")
        wifi = dev.wifi_status()
        self.assertEqual(wifi["radio"], "enabled")
        self.assertEqual(len(wifi["adapters"]), 1)

    def test_missing_firmware_candidates(self):
        candidates = dev.missing_firmware_candidates()
        ids = {c["pci_id"] for c in candidates}
        self.assertEqual(ids, {"1002:73df"})  # AMD GPU, no driver bound
        self.assertNotIn("8086:51f0", ids)    # wifi has iwlwifi bound


class BluetoothAudioTests(DevicesTestCase):
    def test_bluetooth(self):
        status = dev.bluetooth_status()
        self.assertTrue(status["present"])
        self.assertEqual(status["powered"], "yes")
        with self.assertRaises(dev.ConfirmationRequired):
            dev.bluetooth_power(False)
        out = dev.bluetooth_power(False, confirm=True)
        self.assertFalse(out["powered"])
        devices = dev.bluetooth_devices()
        self.assertEqual(devices[0]["name"], "My Keyboard")
        scan = dev.bluetooth_scan(3, confirm=True)
        self.assertEqual(scan["found"][0]["name"], "USB Headset")

    def test_audio(self):
        status = dev.audio_status()
        self.assertEqual(len(status["sinks"]), 2)
        self.assertIn("usb.focusrite", status["sinks"][1]["name"])
        self.assertEqual(status["default_source"],
                         "alsa_input.pci-0000_00_1f.3.mic")
        with self.assertRaises(dev.ConfirmationRequired):
            dev.audio_set_default("sink", "x")
        dev.audio_set_default("sink", "alsa_output.usb.focusrite", confirm=True)
        with self.assertRaises(dev.DeviceError):
            dev.audio_set_volume(999, confirm=True)
        vol = dev.audio_set_volume(80, mute=True, confirm=True)
        self.assertEqual(vol["volume_percent"], 80)
        self.assertTrue(vol["mute"])

    def test_audio_tests_use_stubs_and_clean_up(self):
        before = set(Path(tempfile.gettempdir()).glob("dayo-audio-test-*"))
        out = dev.audio_test_output(confirm=True)
        self.assertTrue(out["played"])
        after = set(Path(tempfile.gettempdir()).glob("dayo-audio-test-*"))
        self.assertEqual(before, after)  # temp wav deleted
        mic = dev.audio_test_mic(1, confirm=True)
        self.assertTrue(mic["recorded"])
        self.assertGreater(mic["bytes"], 44)


class UsbInputPeripheralTests(DevicesTestCase):
    def test_usb(self):
        devices = {d["usb_id"]: d for d in dev.usb_devices()}
        mouse = devices["046d:c52b"]
        self.assertEqual(mouse["product"], "USB Receiver")
        self.assertIn("usbhid", mouse["drivers"])
        self.assertEqual(mouse["compatibility"], dev.STATUS_SUPPORTED)
        self.assertIn("1d6b:0002", devices)

    def test_input_classification(self):
        kinds = {d["name"]: d["kind"] for d in dev.input_devices()}
        self.assertEqual(kinds["Logitech USB Mouse"], "Mouse")
        self.assertIn("Keyboard", kinds["AT Translated Set 2 keyboard"])
        self.assertEqual(kinds["SynPS/2 Synaptics TouchPad"], "Touchpad")

    def test_cameras_printers_scanners(self):
        self.assertEqual(dev.cameras()[0]["name"], "HD Webcam")
        printers = dev.printers()
        self.assertTrue(printers["available"])
        self.assertEqual(printers["default"], "OfficeJet")
        scanners = dev.scanners()
        self.assertTrue(scanners["available"])
        self.assertEqual(len(scanners["scanners"]), 1)


class DriverCenterTests(DevicesTestCase):
    def test_overview(self):
        overview = dev.drivers_overview()
        self.assertEqual(overview["kernel"], "6.12.0-test")
        self.assertIn("nvidia-driver-550",
                      overview["installed_driver_packages"])
        self.assertIn("firmware-iwlwifi",
                      overview["installed_driver_packages"])
        self.assertEqual(len(overview["missing_firmware_candidates"]), 1)

    def test_install_requires_confirmation_then_admin(self):
        with self.assertRaises(dev.ConfirmationRequired):
            dev.driver_install("nvidia-driver-550")
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            with self.assertRaises(dev.DeviceError) as ctx:
                dev.driver_install("nvidia-driver-550", confirm=True)
            self.assertIn("administrator", str(ctx.exception))


class DiagnosticsTests(DevicesTestCase):
    def test_diagnostics_aggregate(self):
        diag = dev.diagnostics()
        self.assertEqual(diag["kernel"], "6.12.0-test")
        self.assertEqual(diag["kernel_log"]["error_lines"], 1)
        self.assertEqual(diag["usb_count"], 2)
        self.assertEqual(len(diag["gpus"]), 2)
        self.assertIn("read-only", diag["notes"])

    def test_overview_counts(self):
        overview = dev.overview()
        self.assertEqual(overview["pci_device_count"], 4)
        self.assertEqual(overview["storage_devices"], 3)
        self.assertEqual(overview["missing_firmware_candidates"], 1)
        self.assertTrue(overview["tools"]["nmcli"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
