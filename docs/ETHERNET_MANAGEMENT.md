# Ethernet Management (Phase 25, §4)

```sh
dayo-net interfaces                       # link, MAC, speed, addresses
dayo-net ethernet set-dhcp "Wired connection 1" --yes
dayo-net ethernet set-static "Wired connection 1" 192.168.1.50/24 \
    --gateway 192.168.1.1 --dns 1.1.1.1,9.9.9.9 --yes
```

## Validation before anything is applied

Plans are checked with `ipaddress` first: host address
must be usable (not network/broadcast), gateway must be
inside the subnet and ≠ host address, DNS entries must
be valid IPv4/IPv6. Invalid plans are rejected with the
specific reason — no partial applies.

## Backup + rollback + disconnect warning

Every apply snapshots the connection's current IPv4/IPv6
settings to `~/.local/share/dayoos/network/backups/`
(mode 0700 dir) *before* modifying, and returns
`rollback_settings` + the warning that address/gateway/
DNS changes may disconnect this session. Settings are
staged in NetworkManager; reactivate the connection (or
reboot) to apply, then verify connectivity and roll
back with the returned settings if needed. DHCP restore
clears addresses/gateway/DNS back to automatic.

## Limits

IPv4 static/DHCP and IPv6 DNS/address plan validation
are unit-tested; live apply against a real connection
(requiring NM + disruption of a real session) is
**IMPLEMENTED BUT NOT HARDWARE-TESTED** here. Link speed
is shown only when the kernel reports it (>0 in /sys).
