# Dayo OS Phase 25 Audit — Advanced Networking & Connectivity Center

## 1. Actual stack (repo-verified, not assumed)

- **Base**: Debian 13 trixie primary (Ubuntu 26.04 resolute
  candidate list also maintained); amd64 primary.
- **Network manager**: NetworkManager is *the* manager —
  `network-manager` + `network-manager-gnome` in both ISO
  lists, `plasma-nm` in `dayoos-desktop`, Calamares
  `networkcfg.conf` backend: `network-manager`. No
  systemd-networkd, no competing manager. Phase 25 builds
  on NM via `nmcli` structured argv; it introduces no
  second manager and no duplicate applet (plasma-nm
  remains the panel widget; Center links to it).
- **Firewall**: nftables (`nftables` in both lists) owned
  by Security Center (`dayo_security.firewall_status()`,
  confirmed apply with rollback, lockout warnings). Phase
  25 delegates status/rules there; it never flushes rules
  and never runs UFW/firewalld alongside.
- **DNS**: no systemd-resolved in lists; NM owns
  `/etc/resolv.conf` per-connection DNS. Phase 25 reads
  resolv.conf + `nmcli` and writes per-connection DNS via
  NM only — no hardcoded provider, no resolver conflict.
- **VPN**: no wireguard/openvpn/strongswan/plugins in ISO
  lists. Detection + NM-plugin guidance only; nothing
  bundled, no provider claims.
- **Diagnostics tools in ISO**: `ip`/`ss` (iproute2 base),
  `ping`, `curl` from base system; `traceroute`/`dig`
  absent from lists → Phase 25 engine detects and guides
  (App Center), never fakes results.
- **Existing Dayo network code reused, not duplicated**:
  Device Manager (`network_interfaces()`, `wifi_status()`
  via /sys + nmcli), Performance (`net_rates` counter
  math), Security (firewall engine), AI actions
  (`network_status` info action), Maintenance `notify()`.

## 2. Sandbox reality (what can be proven here)

Present: `ip -j` (addr/link/route JSON), `ss`, `ping`
(loopback works), `curl`, /sys/class/net (lo+eth0),
/proc/net/dev counters, /etc/resolv.conf.
Absent: nmcli, iw, ethtool, rfkill, traceroute, dig/host,
resolvectl, nft, wg, openvpn, strongswan, notify-send, KDE.
→ nmcli pipeline layers are fake-runner tested (argv +
parsers); inventory/monitor/diagnostics run live against
loopback; Wi-Fi/VPN/hotspot/advanced apply = NOT
HARDWARE-TESTED labels. No destructive tests anywhere.

## 3. Decisions

- Package `dayoos-network` (`dayo_net`): sysinfo, nmcli,
  wifi, ethernet (validated `ipaddress` config), dns,
  firewall (delegate), vpn, proxy, monitor, diagnostics,
  speedtest (opt-in, explicit server), advanced
  (vlan/bridge/bond/mtu/route builders + backup/rollback),
  hotspot (capability-gated), profiles/history (our own
  connection history of *our* actions only), engine
  intents, audit (no SSIDs-passwords/secrets logged;
  SSID in history only as user-visible name).
- Privileged changes: explicit confirmation + pre-change
  backup (connection export / desired-state snapshot) +
  rollback path; NM/polkit authorizes. Kill switch:
  analysis/guidance only in v1 (no reliable NM-native
  switch; never strand the user).
- GUI strings plain English like Phases 17–23 GUIs;
  catalog retrofit inventoried (Phase 24 pattern), no
  "localized app" claim.
- ISO: package in both lists + build.sh regex + SBOM +
  Phase 16 count test (house pattern). No new managers,
  no VPN payloads in base ISO.
