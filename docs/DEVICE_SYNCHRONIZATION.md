# Device Synchronization

Each Dayo OS install generates a persistent local device
identity (random ID + hostname-derived name) stored under
the XDG data home:

```bash
dayo-cloud devices this      # identity of this machine
dayo-cloud devices list      # this device + paired peers
dayo-cloud devices rename --name "Kitchen PC"
dayo-cloud devices payload   # registration payload (local only)
```

## Registration

`registration_payload()` builds the document an identity
provider would receive (device id, name, OS version,
capabilities). **Delivery requires your configured OIDC
issuer's device endpoint — none is operated by Dayo.**
Until such an endpoint is configured, registration is a
local record only, and Dayo says so.

## Pairing & trust

Devices become "paired" through real LAN contact: a
successful paired transfer or discovery records the peer
(id, name, host, last-seen timestamp). `devices pair/unpair`
manage the registry. Unpairing removes the record; the
peer gains nothing further.

## Honest status

- "Last seen" comes from actual contact (transfer or
  discovery reply). Dayo never fabricates "online" states.
- Only devices you paired receive anything; unknown
  devices get no data, no sync, no notifications.
- Revoking a device you've paired is `devices unpair`
  plus, for Dayo ID, sign-out/revocation at your issuer.

## Settings per device

Device-specific overrides live in the same config file
(`~/.config/dayoos/cloud.json`); settings sync respects
per-category toggles and never silently overwrites local
state — see `SETTINGS_SYNCHRONIZATION.md`.
