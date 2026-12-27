# Dayo Network Center Overview (Phase 25)

Native connectivity center over Dayo ISO's real stack:
**NetworkManager** (via `nmcli`) is the one connection
manager, **nftables via Security Center** is the one
firewall, and kernel `/sys` + `/proc` + iproute2 provide
inventory/counters. No competing manager (no
systemd-networkd, UFW or firewalld) is introduced;
`plasma-nm` remains the panel applet.

## Quick start

```sh
dayo-net status                 # full live overview (JSON)
dayo-net interfaces             # /sys inventory + counters
dayo-net wifi status            # adapters + radio state
dayo-net dns status             # resolv.conf + NM DNS
dayo-net firewall status        # via Security Center
dayo-net vpn status             # plugins/binaries detected
dayo-net monitor --interval 2   # sampled rates (no daemon)
dayo-net diag all 127.0.0.1     # ping/dns/ip/route battery
dayo-net why-disconnected       # detected vs possible causes
```

GUI: **Dayo Network Center** (`dayo-network-center`),
11 tabs. Mutating actions need explicit confirmation
(`--yes` in CLI, dialog in GUI), back up prior settings,
and return rollback data. Passwords are never stored
or logged by Dayo.

## Honest status

Sandbox-verified: inventory, counters/monitor, loopback
diagnostics, DNS parsing, validated builders, nmcli and
Security-Center delegation pipelines (fake runners).
NOT HARDWARE-TESTED: live Wi-Fi association/scan on real
adapters, VPN tunnels, hotspot AP mode, and GUI rendering
(no nmcli/iw/wireless/KDE here). See per-topic docs.

Companions: `WIFI_MANAGEMENT.md`, `ETHERNET_MANAGEMENT.md`,
`NETWORK_INTERFACES.md`, `VPN_INTEGRATION.md`,
`DNS_MANAGEMENT.md`, `FIREWALL_INTEGRATION.md`,
`PROXY_CONFIGURATION.md`, `NETWORK_MONITORING.md`,
`NETWORK_DIAGNOSTICS.md`, `ADVANCED_NETWORKING.md`,
`HOTSPOT_AND_SHARING.md`, `NETWORK_SECURITY.md`,
`NETWORK_TROUBLESHOOTING.md`.
