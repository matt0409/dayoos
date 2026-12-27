"""Phase 25 network tests — stdlib only, no root/display.

Live-proven against this sandbox: /sys + /proc inventory,
`ip -j` enrichment, loopback ping/TCP, resolv.conf
parsing, and a loopback HTTP speed-test server.
NetworkManager/Security-Center pipelines are proven with
fake runners (argv + parsers); Wi-Fi/VPN/hotspot/advanced
applies and live rendering are NOT HARDWARE-TESTED here
(no nmcli/iw/wireless/KDE in sandbox). No destructive
tests: nothing here touches the host's real connection.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "usr/lib/python3/dist-packages"))


class FakeRunner:
    """Records argv calls; replies via handler(argv)->(rc,out,err)."""

    def __init__(self, handler=None):
        self.calls = []
        self.handler = handler or (lambda argv: (0, "", ""))

    def __call__(self, argv, timeout=None):
        self.calls.append(list(argv))
        return self.handler(list(argv))


def nm_handler(show_text="ipv4.method: auto\nipv4.addresses: \n"
                         "ipv4.gateway: \nipv4.dns: \n",
               devices_text="eth0:ethernet:connected:Wired\n"
                            "wlan0:wifi:disconnected:\n",
               wifi_text="HomeNet:AA\\:BB\\:11\\:22\\:33\\:44:80:*:WPA2\n"):
    def handler(argv):
        joined = " ".join(argv)
        if "connection show" in joined and "id" in argv:
            return 0, show_text, ""
        if "device status" in joined:
            return 0, devices_text, ""
        if "wifi list" in joined:
            if ":80:" in wifi_text:
                # handled below via direct wifi_text
                pass
            return 0, wifi_text, ""
        if "connection show" in joined:
            return 0, ("Wired:11111111-1111-1111-1111-"
                       "111111111111:802-3-ethernet:eth0\n"
                       "HomeNet:22222222-2222-2222-2222-"
                       "222222222222:802-11-wireless:wlan0\n"
                       "OfficeVPN:33333333-3333-3333-3333-"
                       "333333333333:wireguard:\n"), ""
        if "radio wifi" in joined and len(argv) <= 4:
            return 0, "enabled\n", ""
        return 0, "ok\n", ""
    return handler


class NetworkBase(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.mkdtemp(prefix="dayo25-")
        self.addCleanup(shutil.rmtree, self._tmpdir,
                        ignore_errors=True)
        self.home = Path(self._tmpdir) / "home"
        self.home.mkdir()
        self._env = {
            "HOME": str(self.home),
            "DAYO_NET_HOME": str(Path(self._tmpdir) / "cfg"),
            "DAYO_NET_DATA": str(Path(self._tmpdir) / "data"),
        }
        self._saved = {k: os.environ.get(k) for k in self._env}
        os.environ.update(self._env)
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def run_cli(self, *args, expect=None):
        cmd = [sys.executable, str(ROOT / "usr/bin/dayo-net"),
               *args]
        env = dict(os.environ)
        lib = str(ROOT / "usr/lib/python3/dist-packages")
        env["PYTHONPATH"] = lib + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(cmd, capture_output=True,
                              text=True, env=env, timeout=120)
        if expect is not None:
            self.assertEqual(
                proc.returncode, expect,
                msg=f"{args}: rc={proc.returncode} "
                    f"stderr={proc.stderr}")
        return proc


class SysinfoTests(NetworkBase):
    def test_counters_parse(self):
        from dayo_net import sysinfo
        fake = Path(self._tmpdir) / "dev"
        fake.write_text(
            "Inter-|   Receive                |  Transmit\n"
            " face |bytes    packets errs\n"
            "  eth0: 1000 10 1 2 0 0 0 0 2000 20 0 0 0 0 0 0\n"
            "    lo: 300 3 0 0 0 0 0 0 300 3 0 0 0 0 0 0\n")
        out = sysinfo.counters(fake)
        self.assertEqual(out["eth0"]["rx_bytes"], 1000)
        self.assertEqual(out["eth0"]["tx_bytes"], 2000)
        self.assertEqual(out["eth0"]["rx_dropped"], 2)

    def test_interfaces_shape(self):
        from dayo_net import sysinfo
        ifaces = sysinfo.interfaces()
        self.assertIsInstance(ifaces, list)
        names = [i["name"] for i in ifaces]
        self.assertIn("lo", names)
        lo = next(i for i in ifaces if i["name"] == "lo")
        self.assertEqual(lo["kind"], "loopback")
        for iface in ifaces:
            self.assertIn("mac", iface)
            self.assertIn("counters", iface)

    def test_routes_and_default(self):
        from dayo_net import sysinfo
        routes = sysinfo.routes()
        self.assertIsInstance(routes, list)
        for route in routes:
            self.assertIn("is_default", route)
        default = sysinfo.default_gateway(routes)
        if default:
            self.assertEqual(default["destination"],
                             "default")

    def test_proc_route_fallback(self):
        from dayo_net import sysinfo
        fake = Path(self._tmpdir) / "route"
        # flags/mask little-endian hex; default via eth0
        fake.write_text(
            "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
            "eth0\t00000000\t0101A8C0\t0003\t0\t0\t100\t00000000\n")
        out = sysinfo.routes(proc_route=fake,
                             runner=lambda a, t=None: (1, "", ""))
        # ip -j failed via runner -> proc fallback used
        self.assertTrue(any(r["is_default"] for r in out))


class NmcliTests(NetworkBase):
    def test_split_terse_escapes(self):
        from dayo_net import nmcli
        parts = nmcli.split_terse(r"Home\:Net:AA\:BB:80")
        self.assertEqual(parts, ["Home:Net", "AA:BB", "80"])

    def test_parse_devices_and_connections(self):
        from dayo_net import nmcli
        devs = nmcli.parse_devices(
            "eth0:ethernet:connected:Wired\n"
            "wlan0:wifi:disconnected:\n")
        self.assertEqual(devs[0]["device"], "eth0")
        self.assertEqual(devs[1]["connection"], None)
        conns = nmcli.parse_connections(
            "Wired:uuid-1:802-3-ethernet:eth0\n")
        self.assertEqual(conns[0]["type"],
                         "802-3-ethernet")

    def test_devices_via_fake_runner(self):
        from dayo_net import nmcli
        runner = FakeRunner(nm_handler())
        out = nmcli.devices(runner=runner)
        self.assertTrue(out["available"])
        self.assertEqual(out["devices"][1]["type"], "wifi")
        self.assertIn("nmcli", runner.calls[0][0])

    def test_wifi_scan_parse(self):
        from dayo_net import nmcli
        runner = FakeRunner(nm_handler())
        out = nmcli.wifi_scan(runner=runner)
        nets = out["networks"]
        self.assertEqual(nets[0]["ssid"], "HomeNet")
        self.assertEqual(nets[0]["signal_percent"], 80)

    def test_connect_saved_argv_no_password(self):
        from dayo_net import nmcli
        runner = FakeRunner(lambda argv: (0, "ok", ""))
        nmcli.connect_saved("HomeNet", runner=runner)
        joined = " ".join(runner.calls[0])
        self.assertIn("connection up", joined)
        self.assertNotIn("password", joined)


class WifiTests(NetworkBase):
    def test_status_shape(self):
        from dayo_net import wifi
        out = wifi.status()
        self.assertIn("adapters", out)
        self.assertIsInstance(out["adapters"], list)

    def test_connect_saved_requires_confirm(self):
        from dayo_net import wifi
        with self.assertRaises(wifi.WifiError):
            wifi.connect_saved("HomeNet", confirm=False,
                               runner=FakeRunner())

    def test_forget_requires_confirm(self):
        from dayo_net import wifi
        with self.assertRaises(wifi.WifiError):
            wifi.forget("HomeNet", confirm=False,
                        runner=FakeRunner())

    def test_connect_new_validates_password(self):
        from dayo_net import wifi
        with self.assertRaises(wifi.WifiError):
            wifi.connect_new("HomeNet", password="short",
                             confirm=True,
                             runner=FakeRunner())

    def test_connect_new_never_logs_password(self):
        from dayo_net import wifi, audit
        runner = FakeRunner(lambda argv: (0, "ok", ""))
        wifi.connect_new("HomeNet",
                         password="correct horse 9",
                         confirm=True, runner=runner)
        blob = json.dumps(audit.read_history(10)) \
            + json.dumps(audit.read_audit(10))
        self.assertNotIn("correct horse", blob)
        self.assertIn("HomeNet", blob)

    def test_saved_networks_fake(self):
        from dayo_net import wifi
        runner = FakeRunner(nm_handler())
        out = wifi.saved_networks(runner=runner)
        self.assertTrue(out["available"])
        names = [c["name"] for c in out["saved"]]
        self.assertIn("HomeNet", names)


class EthernetTests(NetworkBase):
    def test_validate_static_ok(self):
        from dayo_net import ethernet
        plan = ethernet.validate_static(
            "192.168.1.50/24", gateway="192.168.1.1",
            dns=["1.1.1.1", "2606:4700:4700::1111"])
        self.assertEqual(plan["gateway"], "192.168.1.1")
        self.assertEqual(len(plan["dns"]), 2)

    def test_validate_static_rejects(self):
        from dayo_net import ethernet
        for cidr, gw in (("192.168.1.0/24", None),
                         ("192.168.1.255/24", None),
                         ("192.168.1.50/24", "10.0.0.1"),
                         ("192.168.1.50/24", "192.168.1.50"),
                         ("not-an-ip", None)):
            with self.assertRaises(ethernet.EthernetError,
                                   msg=f"{cidr} gw={gw}"):
                ethernet.validate_static(cidr, gateway=gw)
        with self.assertRaises(ethernet.EthernetError):
            ethernet.validate_static("192.168.1.50/24",
                                     dns=["not-an-ip"])

    def test_apply_requires_confirm(self):
        from dayo_net import ethernet
        with self.assertRaises(ethernet.EthernetError):
            ethernet.set_static("Wired", "192.168.1.50/24",
                                confirm=False,
                                runner=FakeRunner(nm_handler()))

    def test_apply_static_backup_and_rollback(self):
        from dayo_net import ethernet
        runner = FakeRunner(nm_handler())
        out = ethernet.set_static(
            "Wired", "192.168.1.50/24",
            gateway="192.168.1.1", dns=["1.1.1.1"],
            confirm=True, runner=runner)
        self.assertTrue(out["applied"])
        self.assertTrue(Path(out["backup"]).is_file())
        joined = " ".join(" ".join(c) for c in runner.calls)
        self.assertIn("ipv4.method manual", joined)
        self.assertIn("192.168.1.50/24", joined)
        self.assertTrue(any(k == "ipv4.method"
                            for k, _v in
                            out["rollback_settings"]))


class DnsTests(NetworkBase):
    def test_read_resolv_conf(self):
        from dayo_net import dns
        fake = Path(self._tmpdir) / "resolv.conf"
        fake.write_text("nameserver 1.1.1.1\n"
                        "nameserver 2606:4700:4700::1111\n"
                        "search example.com corp\n")
        out = dns.read_resolv_conf(fake)
        self.assertEqual(len(out["servers"]), 2)
        self.assertEqual(out["search_domains"],
                         ["example.com", "corp"])

    def test_set_dns_requires_confirm(self):
        from dayo_net import dns
        with self.assertRaises(dns.DnsError):
            dns.set_connection_dns("Wired",
                                   servers=["1.1.1.1"],
                                   confirm=False,
                                   runner=FakeRunner())

    def test_set_dns_custom_argv(self):
        from dayo_net import dns
        runner = FakeRunner(nm_handler())
        out = dns.set_connection_dns(
            "Wired", servers=["9.9.9.9"],
            automatic=False, confirm=True,
            runner=runner)
        joined = " ".join(" ".join(c) for c in runner.calls)
        self.assertIn("ipv4.dns 9.9.9.9", joined)
        self.assertIn("Custom DNS", out["privacy_note"])

    def test_flush_unavailable_honest(self):
        from dayo_net import dns
        out = dns.flush_cache()
        self.assertIsInstance(out["flushed"], bool)
        if not out["flushed"]:
            self.assertTrue(out["detail"])


class FirewallTests(NetworkBase):
    def _stub_security(self):
        calls = {}
        cfg = {"enabled": True, "inbound_policy": "deny",
               "outbound_policy": "allow", "rules": []}
        engine = types.SimpleNamespace()
        engine.firewall_status = lambda runner=None: {
            "state": "enabled", "detail": "stub"}
        engine.load_desired_firewall = lambda: dict(cfg)
        engine.validate_firewall_config = \
            lambda c: None
        engine.firewall_warnings = lambda c: []
        def apply_firewall(c, confirm=False,
                           acknowledge_risk=False,
                           runner=None):
            calls["apply"] = (dict(c), confirm,
                              acknowledge_risk)
            return {"applied": True, "warnings": []}
        engine.apply_firewall = apply_firewall
        def add_rule(rule):
            cfg["rules"].append(rule)
            calls["add"] = rule
            return cfg
        engine.add_rule = add_rule
        engine.firewall_add_rule = add_rule
        def remove_rule(rid):
            calls["remove"] = rid
        engine.firewall_remove_rule = remove_rule
        pkg = types.ModuleType("dayo_security")
        pkg.engine = engine
        sys.modules["dayo_security"] = pkg
        sys.modules["dayo_security.engine"] = engine
        self.addCleanup(
            lambda: (sys.modules.pop("dayo_security", None),
                     sys.modules.pop("dayo_security.engine",
                                     None)))
        return calls

    def test_status_delegates(self):
        from dayo_net import firewall
        self._stub_security()
        out = firewall.status(runner=FakeRunner())
        self.assertTrue(out["available"])
        self.assertEqual(out["via"], "dayo_security")

    def test_set_enabled_delegates_with_ack(self):
        from dayo_net import firewall
        calls = self._stub_security()
        out = firewall.set_enabled(
            False, confirm=True, acknowledge_risk=True,
            runner=FakeRunner(lambda a: (0, "ok", "")))
        self.assertTrue(out["applied"])
        self.assertEqual(calls["apply"][0]["enabled"],
                         False)
        self.assertTrue(calls["apply"][2])

    def test_set_enabled_requires_confirm(self):
        from dayo_net import firewall
        self._stub_security()
        with self.assertRaises(firewall.FirewallError):
            firewall.set_enabled(False, confirm=False)

    def test_add_rule_validation(self):
        from dayo_net import firewall
        self._stub_security()
        with self.assertRaises(firewall.FirewallError):
            firewall.add_rule(
                {"direction": "in", "action": "allow",
                 "port": "99999"}, confirm=True)
        out = firewall.add_rule(
            {"direction": "in", "action": "allow",
             "port": "22"}, confirm=True)
        self.assertEqual(out["staged"]["port"], "22")


class VpnProxyTests(NetworkBase):
    def test_tech_status_shape(self):
        from dayo_net import vpn
        out = vpn.tech_status(runner=FakeRunner(nm_handler()))
        self.assertIn("connection_types_seen", out)

    def test_connect_requires_confirm(self):
        from dayo_net import vpn
        with self.assertRaises(vpn.VpnError):
            vpn.connect("OfficeVPN", confirm=False,
                        runner=FakeRunner())

    def test_import_rejects_bad_suffix(self):
        from dayo_net import vpn
        fake = Path(self._tmpdir) / "profile.txt"
        fake.write_text("x")
        with self.assertRaises(vpn.VpnError):
            vpn.import_profile(str(fake), confirm=True,
                               runner=FakeRunner())

    def test_import_wireguard_conf(self):
        from dayo_net import vpn
        fake = Path(self._tmpdir) / "wg.conf"
        fake.write_text("[Interface]\n")
        runner = FakeRunner(lambda argv: (0, "ok", ""))
        out = vpn.import_profile(str(fake), confirm=True,
                                 runner=runner)
        self.assertTrue(out["imported"])
        self.assertIn("wireguard",
                      " ".join(runner.calls[0]))

    def test_kill_switch_honest(self):
        from dayo_net import vpn
        out = vpn.kill_switch_status()
        self.assertFalse(out["supported"])
        self.assertIn("NOT IMPLEMENTED",
                      out["classification"])

    def test_proxy_url_validation(self):
        from dayo_net import proxy
        self.assertEqual(
            proxy.validate_proxy_url("http://px:3128"),
            "http://px:3128")
        with self.assertRaises(proxy.ProxyError):
            proxy.validate_proxy_url(
                "http://user:pass@px:3128")
        with self.assertRaises(proxy.ProxyError):
            proxy.validate_proxy_url("px:3128")

    def test_proxy_system_env_no_secrets(self):
        from dayo_net import proxy
        writes = []
        def fake_write(filename, group, key, value,
                       config_home=None):
            writes.append((filename, group, key, value))
            return {"applied": True}
        out = proxy.set_system_proxy(
            http="http://px.local:3128",
            exclusions=["localhost"], confirm=True,
            config_home=str(Path(self._tmpdir) / "kde"),
            write_kde=fake_write)
        self.assertTrue(out["applied"])
        script = Path(out["env_script"]).read_text()
        self.assertIn("http_proxy", script)
        self.assertNotIn("pass", script.lower())


class MonitorDiagTests(NetworkBase):
    def test_rates_math_and_wrap(self):
        from dayo_net import monitor
        prev = {"eth0": {"rx_bytes": 1000, "tx_bytes": 500,
                         "rx_packets": 1, "tx_packets": 1,
                         "rx_errors": 0, "tx_errors": 0,
                         "rx_dropped": 0, "tx_dropped": 0}}
        curr = {"eth0": {"rx_bytes": 3000, "tx_bytes": 500,
                         "rx_packets": 2, "tx_packets": 1,
                         "rx_errors": 0, "tx_errors": 0,
                         "rx_dropped": 0, "tx_dropped": 0}}
        out = monitor.rates(prev, curr, 2.0)
        self.assertEqual(out["eth0"]["rx_bps"], 1000.0)
        wrapped = {"eth0": dict(curr["eth0"],
                                rx_bytes=10)}
        out2 = monitor.rates(prev, wrapped, 1.0)
        self.assertTrue(out2["eth0"]["counter_wrapped"])
        self.assertEqual(out2["eth0"]["rx_bps"], 0)

    def test_snapshot_live(self):
        from dayo_net import monitor
        out = monitor.snapshot(interval_s=0.1,
                               sleep_fn=lambda s: None)
        self.assertIn("totals_human", out)
        self.assertIn("interfaces", out)

    def test_validate_target_rejects_shell(self):
        from dayo_net import diagnostics
        for bad in ("127.0.0.1; rm -rf /", "a b", "$(x)",
                    "host`id`", ""):
            with self.assertRaises(diagnostics.DiagError,
                                   msg=bad):
                diagnostics.validate_target(bad)

    def test_parse_ping(self):
        from dayo_net import diagnostics
        text = ("2 packets transmitted, 2 received, "
                "0% packet loss\nrtt min/avg/max/mdev = "
                "0.1/0.2/0.3/0.05 ms")
        out = diagnostics.parse_ping(text)
        self.assertEqual(out["loss_percent"], 0.0)
        self.assertEqual(out["rtt"]["avg_ms"], 0.2)

    def test_ping_loopback_live(self):
        from dayo_net import diagnostics
        out = diagnostics.ping("127.0.0.1", count=2)
        if out.get("available"):
            self.assertTrue(out["ok"], out)
        else:
            self.skipTest("ping unavailable")

    def test_tcp_closed_port(self):
        from dayo_net import diagnostics
        out = diagnostics.tcp_connect("127.0.0.1", 1,
                                      timeout_s=2)
        self.assertFalse(out["ok"])

    def test_http_check_rejects_non_http(self):
        from dayo_net import diagnostics
        with self.assertRaises(diagnostics.DiagError):
            diagnostics.http_check("ftp://x")


class SpeedAdvancedTests(NetworkBase):
    def test_speedtest_loopback_server(self):
        from dayo_net import speedtest
        payload = b"x" * (1024 * 1024)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length",
                                 str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                     Handler)
        thread = threading.Thread(target=server.serve_forever,
                                  daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}/file"
        out = speedtest.run_test(url, confirm=True)
        self.assertTrue(out["download"]["ok"], out)
        self.assertGreater(out["download"]["bytes"], 0)
        self.assertEqual(out["server"], url)
        self.assertFalse(out["upload"]["measured"])

    def test_speedtest_requires_confirm(self):
        from dayo_net import speedtest
        with self.assertRaises(speedtest.SpeedTestError):
            speedtest.run_test("http://127.0.0.1/x",
                               confirm=False)

    def test_vlan_validation_and_apply(self):
        from dayo_net import advanced
        with self.assertRaises(advanced.AdvancedError):
            advanced.add_vlan("eth0", 5000, confirm=True,
                              runner=FakeRunner())
        runner = FakeRunner(lambda argv: (0, "ok", ""))
        out = advanced.add_vlan("eth0", 10,
                                confirm=True, runner=runner)
        self.assertTrue(out["applied"])
        self.assertEqual(out["vid"], 10)
        self.assertIn("vlan", " ".join(runner.calls[0]))

    def test_bond_mode_validation(self):
        from dayo_net import advanced
        with self.assertRaises(advanced.AdvancedError):
            advanced.add_bond("bond0", ["eth0"],
                              mode="chaos", confirm=True,
                              runner=FakeRunner())

    def test_mtu_range(self):
        from dayo_net import advanced
        with self.assertRaises(advanced.AdvancedError):
            advanced.set_mtu("Wired", 100, confirm=True,
                             runner=FakeRunner(nm_handler()))

    def test_route_validate_and_apply(self):
        from dayo_net import advanced
        plan = advanced.validate_route(
            "10.10.0.0/16", gateway="192.168.1.254",
            metric=50)
        self.assertIn("10.10.0.0/16", plan["route"])
        runner = FakeRunner(nm_handler())
        out = advanced.add_static_route(
            "Wired", "10.10.0.0/16",
            gateway="192.168.1.254", confirm=True,
            runner=runner)
        self.assertTrue(Path(out["backup"]).is_file())

    def test_ip_link_plan_not_executed(self):
        from dayo_net import advanced
        out = advanced.ip_link_plan("eth0", 1400)
        self.assertFalse(out["executed"])

    def test_hotspot_capability_shape(self):
        from dayo_net import hotspot
        out = hotspot.capability()
        self.assertIn("supported", out)
        self.assertIn("detail", out)

    def test_hotspot_password_validation(self):
        from dayo_net import hotspot
        with self.assertRaises(hotspot.HotspotError):
            hotspot.start("MyAP", password="short",
                          confirm=True,
                          runner=FakeRunner())


class EngineCliTests(NetworkBase):
    def test_overview_keys(self):
        from dayo_net import engine
        out = engine.overview(
            runner=FakeRunner(nm_handler()))
        for key in ("interfaces", "routes", "wifi", "dns",
                    "firewall", "vpn"):
            self.assertIn(key, out)

    def test_why_disconnected_structure(self):
        from dayo_net import engine
        out = engine.why_disconnected(
            runner=FakeRunner(nm_handler()))
        self.assertIn("detected_problems", out)
        self.assertIn("possible_causes", out)
        self.assertIn("detected =", out["note"])

    def test_intents_readonly(self):
        from dayo_net import engine
        runner = FakeRunner(nm_handler())
        for text, intent in (
                ("check my DNS configuration", "dns_status"),
                ("check my VPN status", "vpn_status"),
                ("show my current network status",
                 "status")):
            out = engine.handle_intent(text,
                                       runner=runner)
            self.assertEqual(out["intent"], intent, text)

    def test_intent_connect_saved_needs_confirm(self):
        from dayo_net import engine
        out = engine.handle_intent(
            "connect to my saved Wi-Fi network HomeNet",
            runner=FakeRunner(nm_handler()))
        self.assertEqual(out["intent"],
                         "connect_saved_wifi")
        self.assertFalse(out["executed"])
        self.assertTrue(out["needs_confirmation"])

    def test_intent_unknown(self):
        from dayo_net import engine
        out = engine.handle_intent("make it faster")
        self.assertEqual(out["intent"], "unknown")

    def test_audit_scrubs_secrets(self):
        from dayo_net import audit
        audit.record("test", "password=hunter2")
        blob = json.dumps(audit.read_audit(5))
        self.assertNotIn("hunter2", blob)

    def test_cli_status(self):
        proc = self.run_cli("status", expect=0)
        payload = json.loads(proc.stdout)
        self.assertIn("interfaces", payload)

    def test_cli_diag_ping(self):
        proc = self.run_cli("diag", "ping", "127.0.0.1")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertIn("tool", payload)

    def test_cli_wifi_connect_gate(self):
        proc = self.run_cli("wifi", "connect", "HomeNet")
        self.assertEqual(proc.returncode, 3)

    def test_cli_ethernet_invalid_ip(self):
        proc = self.run_cli("ethernet", "set-static",
                            "Wired", "not-an-ip", "--yes")
        self.assertEqual(proc.returncode, 1)

    def test_cli_unknown(self):
        proc = self.run_cli("frobnicate")
        self.assertEqual(proc.returncode, 2)


class PackagingTests(NetworkBase):
    def test_desktop_entry(self):
        text = (ROOT / "usr/share/applications/"
                "org.dayoos.NetworkCenter.desktop").read_text()
        self.assertIn("Exec=dayo-network-center", text)
        self.assertIn("Categories=Settings;Network;", text)

    def test_debian_control(self):
        text = (ROOT / "debian/control").read_text()
        self.assertIn("Package: dayoos-network", text)
        self.assertIn("Architecture: all", text)

    def test_binaries_executable(self):
        for name in ("dayo-net", "dayo-network-center"):
            path = ROOT / "usr/bin" / name
            self.assertTrue(path.exists(), name)
            self.assertTrue(os.access(path, os.X_OK),
                            f"{name} not executable")

    def test_install_sources_exist(self):
        inst = ROOT / "debian/install"
        for line in inst.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            src = line.split()[0]
            self.assertTrue((ROOT / src).exists(), src)
            self.assertNotIn("*", src)


if __name__ == "__main__":
    unittest.main()
