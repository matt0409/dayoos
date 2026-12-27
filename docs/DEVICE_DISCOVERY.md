# Local Device Discovery

**Permission-gated.** No discovery packet is sent until
you enable `discovery.enabled` (Integrations → LAN
discovery permission). Probes stay on your local network.

## Mechanisms

- **SSDP** (built-in): multicast `M-SEARCH` collecting
  responses for a few seconds. Only **response headers**
  are used — `SERVER` (raw, preserved; manufacturer only
  extracted from the parenthesised vendor segment),
  `LOCATION`, `USN`, `ST`. Description XML is **not**
  fetched in v1, so MAC/firmware are normally absent and
  reported as absent — never invented.
- **DNS-SD/mDNS**: via `avahi-browse` when installed
  (`avahi-utils` in App Center); parses resolved service
  records (name/host/IP/port). Tool absent → reported.
- **Home Assistant discovery**: only through your
  configured HA instance (§3), never by scanning.

## Results

Every record is labelled `lan-discovery (unverified)`
with its mechanism, source IP, and last-seen time, and
only when a device actually responded. In the Center you
identify/organize them (rename via your notes, favorite,
then manage through the real integration — discovered
entries are never silently trusted or controlled).

```bash
dayo-home discover run     # requires the permission toggle
```

## Testing status

SSDP parsing proven against a loopback stub responder
(permission refusal and manufacturer extraction tested).
Avahi path UNTESTED (tool absent). No network outside the
local link is scanned: one multicast group, one port.
