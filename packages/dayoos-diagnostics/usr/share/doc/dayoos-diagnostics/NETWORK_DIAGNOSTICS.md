# Network Diagnostics

Integration with Phase 25 (Network Center). Diagnostics
observes; Network Center manages.

## Live state (kernel truth)

- Interfaces from `/sys/class/net`: operstate, carrier,
  negotiated speed, MTU, MAC, wireless presence.
- Two-sample rates + error/drop deltas from
  `/proc/net/dev` (`dayo-diagnostics monitor`): upload/
  download bytes·s⁻¹ per interface and packet-error
  counters that turn warnings into evidence.
- Default route presence from `/proc/net/route`; DNS
  configuration excerpt from `/etc/resolv.conf` (Network
  Manager owns it — Diagnostics never edits it).

## Diagnostics toolkit

Phase 25's diagnostics (ping/DNS/TCP/HTTP/MTU/routes with
validated argv + timeouts) remain the active toolkit —
see `dayo-net diagnostics` and Network Center. Diagnostics
Center adds the longitudinal view: disconnection history
is the Log Center's grouped journal (NetworkManager/
kernel events), and interface error deltas appear in
monitor output and health evidence.

## Limits

No unauthorized network scanning is performed or offered:
probes target only destinations you name (gateway, DNS
server, a host you type). Wi-Fi signal/RSSI truth comes
from Network Center's nmcli path when hardware supports
it; Diagnostics labels it accordingly.
