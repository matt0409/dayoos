# Dayo Network Center (Phase 25)

Native connectivity center over the real Dayo stack:
NetworkManager (nmcli) for connections, Security Center
(dayo_security) for the single nftables firewall,
/sys + /proc + iproute2 for inventory and counters.

- Wi-Fi scan/connect/saved/forget/radio (secrets stay in
  NetworkManager; never displayed or logged by Dayo)
- Ethernet DHCP/static with validation, backup, rollback
- DNS per-connection via NM; firewall status/rules via
  Security Center delegation; VPN detection/profiles
- System + per-connection proxy (no Dayo-stored secrets)
- Live monitor from kernel counters; diagnostics toolkit
- Opt-in speed test to a server you choose; capability-
  gated hotspot; VLAN/bridge/bond/MTU/routes via NM

Docs: docs/NETWORK_CENTER_OVERVIEW.md and companions in
the Dayo OS repository. plasma-nm remains the panel
applet; no second network manager is introduced.
