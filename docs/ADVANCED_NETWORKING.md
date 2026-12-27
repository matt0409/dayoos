# Advanced Networking (Phase 25, §13)

```sh
dayo-net advanced vlan eth0 10 --yes
dayo-net advanced bridge br0 eth0 wlan0 --yes
dayo-net advanced bond bond0 active-backup eth0 eth1 --yes
dayo-net advanced mtu "Wired connection 1" 1500 --yes
dayo-net advanced route "Wired connection 1" 10.10.0.0/16 \
    --gateway 192.168.1.254 --metric 50 --yes
```

All advanced changes are **NetworkManager connection
operations** (polkit authorizes), built as validated
argv: interface-name rules (≤15 chars), VLAN IDs
1–4094, bond modes from NM's set, MTU 576–9000 (jumbo
warns about end-to-end support), strict route/gateway
`ipaddress` validation. VLAN/bridge/bond are created
**disabled** (`autoconnect no`) for review before
activation, with a delete-connection rollback returned.

MTU and static routes snapshot the connection first
(backup JSON under `~/.local/share/dayoos/network/backups/`) and return
rollback settings. Direct `ip link set` is exposed only
as a *plan* (`ip_link_plan`, never executed): kernel
mutation belongs to NM/pkexec paths, not an unrestricted
root shell in the GUI.

## Limits

Builders/validators/rollback data are fake-runner
tested. Creating live VLANs/bridges/bonds, jumbo MTU,
or policy routes on real hardware is
**IMPLEMENTED BUT NOT HARDWARE-TESTED** (sandbox has no
NM, one virtual NIC, and no CAP_NET_ADMIN guarantees).
IPv6 static/DNS configuration reuses the validated
Ethernet/DNS paths (`--family ipv6` where exposed).
Interface priorities = NM connection autoconnect/
metric settings via the same modify path.
