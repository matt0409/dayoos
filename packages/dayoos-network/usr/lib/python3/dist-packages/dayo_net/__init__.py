"""Dayo Networking & Connectivity Center runtime (Phase 25).

Native integration over the real Linux stack as shipped
in Dayo ISO: NetworkManager (`nmcli`) is the connection
manager, nftables via Security Center is the firewall,
tzdb/iprute2/proc-sysfs provide inventory and counters.
No second network manager is introduced. Statuses always
come from the system; absent tools yield honest
"unavailable" results, never simulated data.
"""

NET_VERSION = "1.0.0"
PACKAGE = "dayoos-network"
