# Virtual networking

Modes (libvirt): **nat** (guests reach out through
the host, inbound unpublished), **isolated** (guest-
only LAN, no host/internet route), **bridged**
(guests join your LAN — LAN exposure, confirmation
required, needs an existing host bridge),
**none** (no interface).

```sh
dayo-virt net-list
dayo-virt net-bridges
dayo-virt net-create labnet --mode isolated --subnet 192.168.100.0/24
dayo-virt net-create natvm
```

- DHCP ranges and the gateway are generated in the
  network XML; DNS inside guests follows the NAT
  forwarder or your guest settings.
- Port publishing (containers) and bridged networks
  are exposure-gated with explicit confirmation.
- Host Wi-Fi/Ethernet/VPN remain Network Center
  (Phase 25) territory — Dayo virtualization never
  reconfigures host networking silently.
  `dayo-virt net-info` shows libvirt-network state;
  host context is one click away in Network Center.
- Firewall: libvirt manages its own NAT rules;
  Dayo never disables the host firewall.
