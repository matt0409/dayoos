# VPN Integration (Phase 25, §6)

## What Dayo supports (detection-first)

```sh
dayo-net vpn status     # wg/openvpn/strongswan binaries + NM types seen
dayo-net vpn profiles   # NM connections of VPN types
dayo-net vpn connect OfficeVPN --yes
dayo-net vpn import ~/wg0.conf --yes        # WireGuard
dayo-net vpn import ~/client.ovpn --yes     # OpenVPN
dayo-net vpn kill-switch                    # honest status
```

Dayo ISO bundles **no VPN provider, no plugins and no
keys**, and claims no anonymity. Install
`network-manager-wireguard` / `-openvpn`,
`wireguard-tools`, `openvpn` or `strongswan` via App
Center; whatever NM plugins exist then drive profiles.
Imports go through `nmcli connection import` on a
user-chosen `.conf`/`.ovpn` — Dayo never parses or
executes profile contents. Connect/disconnect need
confirmation; results carry a DNS/routing leak warning
(verify with `dayo-net dns status` after connecting).

## Kill switch — honest NOT IMPLEMENTED (reliable)

NetworkManager has no native kill switch. A
firewall-based “block non-VPN egress” rule would live
in Security Center rules and can strand connectivity if
misapplied (including DNS), so Phase 25 reports status
and guidance instead of pretending. Use your provider
client's kill switch where offered; Dayo will not
silently enable egress-blocking rules.

## Limits

Profile listing/import/connect argv pipelines are
fake-runner tested; real tunnels, handshake, split
tunneling and MTU behaviour are
**IMPLEMENTED BUT NOT HARDWARE-TESTED** (no plugins,
binaries or network here). Traffic stats shown are the
underlying interface counters (`dayo-net interfaces`),
not per-tunnel attribution.
