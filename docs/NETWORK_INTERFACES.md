# Network Interfaces (Phase 25, §5)

```sh
dayo-net interfaces   # name/kind/MAC/MTU/state/driver/speed/addresses/counters
ip -j addr            # raw iproute2 view (same data, direct)
```

## Sources (actual kernel data, nothing invented)

- `/sys/class/net/<iface>/`: `address` (MAC), `mtu`,
  `operstate`, `carrier`, `speed` (None when kernel
  reports -1/0, e.g. loopback/virtual), driver via
  `device/driver` symlink.
- Kind classification: `phy80211`/`wireless` → wireless;
  `bridge/` dir → bridge; `bonding` → bond; loopback
  type 772/`lo`; otherwise ethernet. USB adapters appear
  as ordinary names (e.g. `enx…`) with their real driver.
- `/proc/net/dev`: rx/tx bytes, packets, errors, drops.
- `ip -j addr/route` enrichment when iproute2 exists:
  IPv4+IPv6 addresses with prefix/scope, routes with
  gateway/device, default route detection. Falls back
  to `/proc/net/route` parsing without `ip`.

Device Manager (Phase 9) exposes the same /sys view for
hardware inventory; Network Center adds counters,
addresses and routes. No field is fabricated: unknown
speed/driver stays `null`, which the UI/docs state.
