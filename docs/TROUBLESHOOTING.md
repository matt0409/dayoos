# Smart Home Troubleshooting

Start with `dayo-home doctor` (tool presence) and
`dayo-home status` (configured vs not). Most empty
screens mean "not configured yet" — Dayo says so plainly
instead of showing fake devices.

## Home Assistant

| Symptom | Fix |
|---|---|
| `not configured` | `dayo-home ha configure --url http://your-ha:8123`, then `ha set-token` |
| 401 everywhere | Token wrong/expired — issue a new long-lived token in HA and `set-token` again |
| Reachable but areas empty | Areas need the WebSocket API; check `ha areas` error text |
| TLS errors | Self-signed cert: either trust its CA in the system store or (not recommended) set `verify_tls: false` — status shows this choice |
| Control rc1 with HA error | HA refused (entity missing, service invalid) — the error body is shown; fix in HA |

## MQTT

| Symptom | Fix |
|---|---|
| connect test fails auth | Username/password mismatch (broker logs are authoritative); password lives in Secret Service/memory — re-set via Integrations tab |
| Connected, no discovery devices | Subscribe topics may miss retained configs; temporarily subscribe and check the broker retained messages match `homeassistant/+/+/config` |
| Publish refused rc3 | Topic outside `publish_prefixes` — add the prefix deliberately in config |
| TLS handshake fails | Wrong port (1883 vs 8883), CA mismatch, or hostname differs from cert CN/SAN |

## Zigbee / Matter / Bluetooth

- Zigbee tab shows **hints** (serial nodes, USB VID:PID).
  No coordinator is claimed without testing one.
  Pairing happens in Zigbee2MQTT's own UI — never by Dayo.
- Matter tab is EXPERIMENTAL detection only; commission
  devices with a real controller (e.g. HA + border router)
  and control them through HA.
- Bluetooth: install `bluez` via App Center; scans need
  the Bluetooth toggle + confirmation. Arbitrary BLE
  control is NOT IMPLEMENTED (manufacturer protocols).

## Discovery

`discover run` rc2 = permission toggle off (by design).
Empty results are normal on networks without responders.
Avahi records need `avahi-utils` installed.

## Safety refusals are features

rc3 on locks/covers/climate = confirmation required
(re-run with `--yes`). Camera `blocked` = grant camera
access in Integrations first. Neither is a bug.
