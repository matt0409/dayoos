"""Phase 13→14 Dayo Security Center engine tests.

Everything privileged is exercised through fake runners and temp
paths: no real nft/clamscan/flatpak/pkexec calls happen here. The
sandbox (and CI) have none of those binaries — parsers, renderers,
lockout guards, quarantine and rollback logic are what is proven;
real enforcement is a host-verification item.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "dayoos-security"
                       / "usr" / "lib" / "python3" / "dist-packages"))

from dayo_security import engine as sec  # noqa: E402


def write(path, text, mode=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode is not None:
        os.chmod(path, mode)
    return path


def fake_runner(table=None, default=(0, "", "")):
    calls = []

    def fake(args, timeout=30, input_text=None):
        calls.append(list(args))
        joined = " ".join(args)
        for prefix, value in (table or {}).items():
            if joined.startswith(prefix):
                return value(args) if callable(value) else value
        return default

    fake.calls = calls
    return fake


class FirewallRenderTests(unittest.TestCase):
    def test_default_render(self):
        text = sec.render_nftables(sec.default_firewall_config())
        self.assertIn("table inet dayo_filter", text)
        self.assertIn("policy drop;", text)       # inbound deny
        self.assertIn("policy accept;", text)     # outbound allow
        self.assertIn('iif "lo" accept', text)
        self.assertIn("established,related", text)
        self.assertIn("hook forward priority 0; policy drop;", text)

    def test_rules_render(self):
        cfg = sec.default_firewall_config()
        cfg["rules"] = [
            {"id": "a", "direction": "in", "action": "allow",
             "protocol": "tcp", "port": "22",
             "source": "192.168.1.0/24"},
            {"id": "b", "direction": "in", "action": "allow",
             "protocol": "udp", "port": "5353", "interface": "eth0"},
            {"id": "c", "direction": "out", "action": "deny",
             "protocol": "tcp", "port": "25"},
            {"id": "d", "direction": "in", "action": "allow",
             "protocol": "any", "source": "2001:db8::/32"},
        ]
        text = sec.render_nftables(cfg)
        self.assertIn("ip saddr 192.168.1.0/24 tcp dport 22 accept", text)
        self.assertIn('iifname "eth0" udp dport 5353 accept', text)
        self.assertIn("tcp dport 25 drop", text)
        self.assertIn("ip6 saddr 2001:db8::/32 accept", text)

    def test_disabled_render_flush_only(self):
        cfg = sec.default_firewall_config()
        cfg["enabled"] = False
        text = sec.render_nftables(cfg)
        self.assertNotIn("dayo_filter", text)
        self.assertIn("flush ruleset", text)

    def test_validation_rejects_bad_input(self):
        base = sec.default_firewall_config()
        for bad_rule in (
                {"direction": "sideways", "action": "allow"},
                {"direction": "in", "action": "maybe"},
                {"direction": "in", "action": "allow",
                 "protocol": "sctp"},
                {"direction": "in", "action": "allow", "port": "99999"},
                {"direction": "in", "action": "allow",
                 "port": "9000-8000"},
                {"direction": "in", "action": "allow",
                 "source": "not-a-cidr"},
                {"direction": "in", "action": "allow",
                 "interface": "eth0; rm -rf /"},
        ):
            cfg = {**base, "rules": [bad_rule]}
            with self.assertRaises(sec.SecurityError, msg=str(bad_rule)):
                sec.validate_firewall_config(cfg)
        with self.assertRaises(sec.SecurityError):
            sec.validate_firewall_config(
                {**base, "inbound_policy": "sometimes"})

    def test_warnings(self):
        default = sec.default_firewall_config()
        warnings = sec.firewall_warnings(default)
        self.assertTrue(any("port 22" in w for w in warnings))
        with_ssh = {**default, "rules": [
            {"id": "s", "direction": "in", "action": "allow",
             "protocol": "tcp", "port": "22"}]}
        self.assertFalse(any("port 22" in w
                             for w in sec.firewall_warnings(with_ssh)))
        out_deny = sec.firewall_warnings(
            {**with_ssh, "outbound_policy": "deny"})
        self.assertTrue(any("Outbound" in w for w in out_deny))
        disabled = sec.firewall_warnings({**default, "enabled": False})
        self.assertTrue(any("DISABLED" in w for w in disabled))


class FirewallApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-fw-test-"))
        self.conf = self.tmp / "nftables.conf"
        self.state = self.tmp / "etc" / "dayoos" / "security-state.json"

    def test_apply_records_previous_and_writes(self):
        write(self.conf, "# stock debian template\nflush ruleset\n")
        runner = fake_runner()
        result = sec._apply_firewall_internal(
            sec.default_firewall_config(), self.conf, self.state,
            runner, acknowledge_risk=True)
        self.assertTrue(result["applied"])
        self.assertIn("dayo_filter", self.conf.read_text())
        saved = json.loads(self.state.read_text())
        self.assertIn("stock debian template",
                      saved["firewall_previous"]["content"])
        joined = [" ".join(c) for c in runner.calls]
        self.assertTrue(any("nft -c -f" in j for j in joined))
        self.assertTrue(any("systemctl enable nftables" in j
                            for j in joined))

    def test_syntax_failure_leaves_file_untouched(self):
        write(self.conf, "original\n")
        runner = fake_runner({"nft -c": (1, "", "syntax error")})
        with self.assertRaises(sec.SecurityError):
            sec._apply_firewall_internal(
                sec.default_firewall_config(), self.conf, self.state,
                runner, acknowledge_risk=True)
        self.assertEqual(self.conf.read_text(), "original\n")
        self.assertFalse(self.state.exists())

    def test_lockout_refused_without_acknowledgement(self):
        runner = fake_runner()
        with self.assertRaises(sec.SecurityError) as ctx:
            sec._apply_firewall_internal(
                sec.default_firewall_config(), self.conf, self.state,
                runner, acknowledge_risk=False)
        self.assertIn("lockout", str(ctx.exception).lower())
        self.assertFalse(self.conf.exists())
        self.assertEqual(runner.calls, [])

    def test_restore_roundtrip(self):
        write(self.conf, "previous-content\n")
        sec._apply_firewall_internal(
            sec.default_firewall_config(), self.conf, self.state,
            fake_runner(), acknowledge_risk=True)
        self.assertNotEqual(self.conf.read_text(), "previous-content\n")
        result = sec._restore_firewall_internal(
            self.conf, self.state, fake_runner())
        self.assertTrue(result["restored"])
        self.assertEqual(self.conf.read_text(), "previous-content\n")
        saved = json.loads(self.state.read_text())
        self.assertNotIn("firewall_previous", saved)

    def test_restore_without_previous_fails(self):
        with self.assertRaises(sec.SecurityError):
            sec._restore_firewall_internal(self.conf, self.state,
                                           fake_runner())

    def test_status_states(self):
        with mock.patch.object(sec, "_which", return_value=None):
            self.assertEqual(sec.firewall_status()["state"],
                             sec.UNSUPPORTED)
        runner = fake_runner({
            "systemctl is-active": (0, "active\n", ""),
            "nft list ruleset": (0, "table inet dayo_filter { }", ""),
        })
        with mock.patch.object(sec, "_which", return_value="/usr/sbin/nft"):
            status = sec.firewall_status(runner)
        self.assertEqual(status["state"], sec.ENABLED)
        self.assertTrue(status["dayo_table"])


class ClamAvTests(unittest.TestCase):
    def test_parse_output(self):
        text = ("/tmp/eicar.com: Eicar-Test-Signature FOUND\n"
                "/tmp/ok.txt: OK\n"
                "/a/b: Win.Test.EICAR_HDB-1 FOUND\n")
        found = sec.parse_clam_output(text)
        self.assertEqual(len(found), 2)
        self.assertIn("EICAR", found[1]["virus"])

    def test_scan_with_fake_runner(self):
        runner = fake_runner(default=(1, "/tmp/x: Win.Test.EICAR_HDB-1 FOUND\n", ""))
        with mock.patch.object(sec, "_which",
                               return_value="/usr/bin/clamscan"):
            result = sec.scan_paths(["/tmp/x"], runner=runner)
        self.assertEqual(len(result["detections"]), 1)
        self.assertIn("-r", runner.calls[0]) if Path("/tmp/x").is_dir() \
            else None

    def test_scan_without_scanner_raises(self):
        with mock.patch.object(sec, "_which", return_value=None):
            with self.assertRaises(sec.SecurityError):
                sec.scan_paths(["/tmp"])

    def test_signature_freshness(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-clamdb-"))
        db = write(tmp / "main.cvd", "x")
        old = 10 * 86400
        os.utime(db, (Path(db).stat().st_atime - old,
                      Path(db).stat().st_mtime - old))
        with mock.patch.dict(os.environ,
                             {"DAYO_SECURITY_CLAMAV_DB": str(tmp)}), \
             mock.patch.object(sec, "_which",
                               return_value="/usr/bin/clamscan"):
            status = sec.clamav_status()
        self.assertTrue(status["signature_db_installed"])
        self.assertTrue(status["signature_stale"])
        self.assertGreater(status["signature_age_days"], 9)


class QuarantineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-quar-test-"))
        patcher = mock.patch.dict(
            os.environ, {"XDG_DATA_HOME": str(self.tmp)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.payload = write(self.tmp / "Downloads" / "evil.bin",
                             "not really malware")

    def test_quarantine_restore_roundtrip(self):
        with self.assertRaises(sec.ConfirmationRequired):
            sec.quarantine_file(self.payload, confirm=False)
        meta = sec.quarantine_file(self.payload, confirm=True,
                                   virus="Test.Virus")
        self.assertFalse(self.payload.exists())
        self.assertEqual(len(meta["sha256"]), 64)
        listed = sec.list_quarantine()
        self.assertEqual([i["id"] for i in listed], [meta["id"]])
        result = sec.restore_quarantined(meta["id"], confirm=True)
        self.assertTrue(Path(result["restored_to"]).exists())
        self.assertEqual(sec.list_quarantine(), [])

    def test_restore_never_overwrites(self):
        meta = sec.quarantine_file(self.payload, confirm=True)
        write(self.payload, "replacement")
        with self.assertRaises(sec.SecurityError):
            sec.restore_quarantined(meta["id"], confirm=True)

    def test_remove_requires_confirm(self):
        meta = sec.quarantine_file(self.payload, confirm=True)
        with self.assertRaises(sec.ConfirmationRequired):
            sec.remove_quarantined(meta["id"], confirm=False)
        sec.remove_quarantined(meta["id"], confirm=True)
        self.assertEqual(sec.list_quarantine(), [])


class FlatpakPermissionTests(unittest.TestCase):
    INFO = ("[Context]\nshared=network;ipc;\nsockets=x11;wayland;"
            "pulseaudio;\ndevices=dri;\n[Environment]\n"
            "PATH=/app/bin\n")

    def test_parse_permissions(self):
        perms = sec._parse_flatpak_permissions(self.INFO)
        self.assertIn("network", perms["Context"]["shared"])
        self.assertIn("pulseaudio", perms["Context"]["sockets"])

    def test_apps_inventory_fake_runner(self):
        def runner(args, timeout=30, input_text=None):
            joined = " ".join(args)
            if joined.startswith("flatpak list"):
                return 0, "org.example.App\tExample App\t1.0\n", ""
            if "show-permissions" in joined:
                return 0, self.INFO, ""
            return 1, "", "unexpected"

        with mock.patch.object(sec, "_which",
                               return_value="/usr/bin/flatpak"):
            result = sec.flatpak_apps(runner)
        self.assertEqual(result["state"], sec.ENABLED)
        self.assertTrue(result["apps"][0]["network"])

    def test_revoke_network_argv_and_guards(self):
        runner = fake_runner()
        with mock.patch.object(sec, "_which",
                               return_value="/usr/bin/flatpak"):
            with self.assertRaises(sec.ConfirmationRequired):
                sec.flatpak_set_network("org.example.App", False,
                                        confirm=False, runner=runner)
            sec.flatpak_set_network("org.example.App", False,
                                    confirm=True, runner=runner)
        self.assertEqual(runner.calls[0][:3],
                         ["flatpak", "override", "--noshare=network"])
        with self.assertRaises(sec.SecurityError):
            sec.flatpak_set_network("bad;id", False, confirm=True,
                                    runner=runner)


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dayo-acct-test-"))
        etc = self.tmp / "etc"
        write(etc / "passwd",
              "root:x:0:0:root:/root:/bin/bash\n"
              "daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin\n"
              "alice:x:1000:1000:Alice:/home/alice:/bin/bash\n"
              "nobody:x:65534:65534:nobody:/nonexistent:"
              "/usr/sbin/nologin\n")
        write(etc / "group",
              "sudo:x:27:alice\nadm:x:4:alice,root\nusers:x:100:\n")
        write(etc / "sudoers.d" / "alice", "alice ALL=(ALL) ALL\n")
        write(etc / "shadow", "alice:$6$HASHMARKER$hashvalue:19000:::\n")
        write(etc / "login.defs",
              "PASS_MAX_DAYS 90\nPASS_MIN_DAYS 7\n# comment\n")
        write(etc / "pam.d" / "common-auth",
              "auth required pam_faillock.so preauth\n")
        self.etc = etc

    def test_account_overview_never_reads_shadow(self):
        overview = sec.account_overview(self.etc)
        names = [u["name"] for u in overview["interactive_users"]]
        self.assertEqual(names, ["alice"])
        self.assertEqual(overview["admin_group_members"]["sudo"],
                         ["alice"])
        self.assertNotIn("HASHMARKER", json.dumps(overview))

    def test_password_policy(self):
        policy = sec.password_policy(self.etc)
        self.assertEqual(policy["login_defs"]["PASS_MAX_DAYS"], "90")
        self.assertTrue(policy["faillock_present"])

    def test_screen_lock_and_autologin(self):
        cfg = self.tmp / "config"
        write(cfg / "kscreenlockerrc",
              "[Daemon]\nAutolock=true\nTimeout=5\n")
        lock = sec.screen_lock_status(cfg)
        self.assertEqual(lock["state"], sec.ENABLED)
        write(self.etc / "sddm.conf", "[Autologin]\nUser=alice\n")
        auto = sec.autologin_status(self.etc)
        self.assertEqual(auto["state"], sec.WARNING)
        self.assertIn("alice", auto["detail"])

    def test_parse_last(self):
        rows = sec.parse_last_output(
            "alice pts/0 192.168.1.5 Mon Dec 27 10:00 still logged in\n"
            "btmp begins Fri Dec 25 00:00\n")
        self.assertEqual(rows[0]["user"], "alice")
        self.assertEqual(rows[0]["host"], "192.168.1.5")


class EncryptionIntegrityTests(unittest.TestCase):
    def test_parse_lsblk_and_crypttab(self):
        rows = sec.parse_lsblk(
            "NAME TYPE FSTYPE\nsda disk part\nsda1 part cryptsetup\n"
            "luks0 crypt crypto_LUKS\n")
        crypt = [r for r in rows if r["type"] == "crypt"]
        self.assertEqual(len(crypt), 1)
        self.assertEqual(sec.parse_crypttab("luks-sda2 UUID=x none\n# c\n"),
                         ["luks-sda2"])

    def test_encryption_detects_mapper_root(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-enc-test-"))
        proc = tmp / "proc"
        write(proc / "mounts",
              "/dev/mapper/dayo-root / ext4 rw,relatime 0 0\n")
        runner = fake_runner(default=(0, "sda disk\n", ""))
        info = sec.encryption_info(runner, etc=tmp / "etc", proc=proc)
        self.assertTrue(info["root_on_mapper"])

    def test_secureboot_efivar_parse(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-sb-test-"))
        efi = tmp / "sys" / "firmware" / "efi" / "efivars"
        efi.mkdir(parents=True)
        name = "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
        for value, expected in ((1, sec.ENABLED), (0, sec.DISABLED)):
            (efi / name).write_bytes(bytes([7, 0, 0, 0, value]))
            with mock.patch.object(sec, "_which", return_value=None):
                status = sec.secure_boot_status(
                    sys_root_path=tmp / "sys")
            self.assertEqual(status["state"], expected)
        (efi / name).unlink()
        with mock.patch.object(sec, "_which", return_value=None):
            status = sec.secure_boot_status(sys_root_path=tmp / "sys")
        self.assertEqual(status["state"], sec.UNSUPPORTED)

    def test_module_signing(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-mod-test-"))
        write(tmp / "proc" / "sys" / "kernel" / "module_sig_enforce",
              "1\n")
        write(tmp / "sys" / "kernel" / "security" / "lockdown",
              "[integrity] none confidentiality\n")
        status = sec.module_signing_status(tmp / "sys", tmp / "proc")
        self.assertEqual(status["state"], sec.ENABLED)
        self.assertEqual(status["lockdown"], "integrity")

    def test_trusted_yes_scan_and_critical_modes(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-repo-test-"))
        write(tmp / "apt" / "sources.list.d" / "vendor.sources",
              "Types: deb\nURIs: https://example.invalid/debian\n"
              "Suites: stable\nTrusted: yes\n")
        findings = sec._scan_trusted_yes(tmp / "apt")
        self.assertEqual(len(findings), 1)
        write(tmp / "etc" / "shadow", "x", mode=0o640)
        write(tmp / "etc" / "gshadow", "x", mode=0o664)
        report = {r["path"]: r for r in sec.critical_file_modes(tmp)}
        self.assertTrue(report["/etc/shadow"]["ok"])
        self.assertFalse(report["/etc/gshadow"]["ok"])

    def test_world_writable_sample(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-ww-test-"))
        write(tmp / "etc" / "ok.conf", "x", mode=0o644)
        write(tmp / "etc" / "bad.conf", "x", mode=0o666)
        findings = sec.world_writable_sample(str(tmp / "etc"))
        self.assertEqual([Path(f).name for f in findings], ["bad.conf"])


class NetworkParseTests(unittest.TestCase):
    TCP = ("  sl  local_address rem_address   st tx_queue rx_queue "
           "tr tm->when retrnsmt   uid  timeout inode\n"
           "   0: 0100007F:1F90 00000000:0000 0A 00000000:00000000 "
           "00:00000000 00000000  1000        0 424242 1 0 0 0\n"
           "   1: 020010AC:0050 030010AC:9C40 01 00000000:00000000 "
           "00:00000000 00000000  1000        0 424243 1 0 0 0\n")

    def test_parse_and_decode(self):
        rows = sec.parse_proc_net(self.TCP)
        self.assertEqual(rows[0]["address"], "127.0.0.1")
        self.assertEqual(rows[0]["port"], 8080)
        self.assertEqual(rows[0]["state"], 0x0A)
        self.assertEqual(rows[1]["address"], "172.16.0.2")
        v6 = sec._decode_ipv6("00000000000000000000000001000000")
        self.assertEqual(v6, "::1")

    def test_listening_ports_with_process(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-ports-test-"))
        write(tmp / "proc" / "net" / "tcp", self.TCP)
        sockdir = tmp / "proc" / "555" / "fd"
        sockdir.mkdir(parents=True)
        os.symlink("socket:[424242]", sockdir / "3")
        write(tmp / "proc" / "555" / "comm", "sshd\n")
        ports = sec.listening_ports(tmp / "proc")
        listeners = [p for p in ports if p["protocol"] == "tcp"]
        self.assertEqual(len(listeners), 1)  # established filtered out
        self.assertEqual(listeners[0]["process"], "sshd")
        self.assertFalse(listeners[0]["world_reachable"])

    def test_dns_status(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-dns-test-"))
        write(tmp / "etc" / "resolv.conf", "nameserver 127.0.0.53\n")
        status = sec.dns_status(tmp / "etc")
        self.assertTrue(status["systemd_resolved_stub"])


class AssessmentLogsNotifyTests(unittest.TestCase):
    def test_assessment_no_score_and_states(self):
        canned = {
            "firewall_status": {"state": sec.ENABLED, "detail": "ok"},
            "encryption_info": {"state": sec.DISABLED,
                                "detail": "no LUKS"},
            "secure_boot_status": {"state": sec.UNSUPPORTED,
                                   "detail": "bios"},
            "apparmor_status": {"state": sec.ENABLED, "detail": "on"},
            "selinux_status": {"state": sec.UNSUPPORTED,
                               "detail": "n/a"},
            "clamav_status": {"state": sec.ENABLED,
                              "signature_stale": True,
                              "detail": "old db"},
            "screen_lock_status": {"state": sec.ENABLED,
                                   "detail": "on"},
            "autologin_status": {"state": sec.ENABLED,
                                 "detail": "off"},
            "module_signing_status": {"state": sec.ENABLED,
                                      "detail": "1"},
            "repository_integrity": {"state": sec.ENABLED,
                                     "detail": "signed"},
            "security_updates": {"state": sec.ATTENTION,
                                 "detail": "2 pending"},
        }
        patches = [mock.patch.object(sec, name, return_value=value)
                   for name, value in canned.items()]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        controls = sec.assess()
        blob = json.dumps(controls).lower()
        self.assertNotIn("score", blob)
        states = {c["id"]: c["state"] for c in controls}
        self.assertEqual(states["firewall"], sec.ENABLED)
        self.assertEqual(states["antivirus"], sec.WARNING)  # stale DB
        self.assertEqual(states["security-updates"], sec.ATTENTION)
        self.assertEqual(states["disk-encryption"], sec.DISABLED)

    def test_dpkg_log_parse_and_redaction(self):
        events = sec.parse_dpkg_log(
            "2026-12-27 10:00:00 install nginx:amd64 1.24-1\n"
            "2026-12-27 10:01:00 upgrade openssl:amd64 3.0.1 3.0.2\n"
            "2026-12-27 10:02:00 status installed foo\n")
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["package"], "nginx:amd64")
        redacted = sec.redact_line("password=hunter2 token: abc12345")
        self.assertIn("[redacted]", redacted)
        self.assertNotIn("hunter2", redacted)

    def test_history_roundtrip(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-hist-test-"))
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(tmp)}):
            sec.record_event("firewall-applied", "test change")
            events = sec.read_history()
        self.assertEqual(events[0]["kind"], "firewall-applied")

    def test_notification_dedup(self):
        tmp = Path(tempfile.mkdtemp(prefix="dayo-notify-test-"))
        sent = []
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(tmp)}), \
             mock.patch.object(sec, "firewall_status",
                               return_value={"state": sec.DISABLED}), \
             mock.patch.object(sec, "clamav_status",
                               return_value={"state": sec.ENABLED,
                                             "signature_stale": False}):
            first = sec.check_notifications(
                notifier=lambda t, b: sent.append((t, b)))
            second = sec.check_notifications(
                notifier=lambda t, b: sent.append((t, b)))
        self.assertEqual(len(first["notified"]), 1)
        self.assertEqual(len(second["notified"]), 0)
        self.assertEqual(len(sent), 1)


class CliSmokeTests(unittest.TestCase):
    def test_cli_assess_preview_and_refusal(self):
        import subprocess
        env = dict(os.environ)
        env["PYTHONPATH"] = str(
            ROOT / "packages" / "dayoos-security" / "usr" / "lib"
            / "python3" / "dist-packages")
        cli = str(ROOT / "packages" / "dayoos-security" / "usr" / "bin"
                  / "dayo-security")
        assess = subprocess.run([sys.executable, cli, "assess"],
                                capture_output=True, text=True, env=env)
        self.assertEqual(assess.returncode, 0, assess.stderr)
        self.assertIn("No numeric security score", assess.stdout)
        preview = subprocess.run([sys.executable, cli, "firewall",
                                  "preview"],
                                 capture_output=True, text=True, env=env)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("dayo_filter", preview.stdout)
        refuse = subprocess.run([sys.executable, cli, "firewall",
                                 "apply"],
                                capture_output=True, text=True, env=env)
        self.assertEqual(refuse.returncode, 1)
        self.assertIn("Nothing was changed", refuse.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
