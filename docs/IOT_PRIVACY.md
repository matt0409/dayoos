# IoT Privacy

## What Smart Home is (and isn't)

- Optional and inert by default: no integration connects,
  no discovery runs, no notification fires until you
  configure and enable it.
- Dayo operates **no smart-home cloud**: device data
  flows between your devices and *your* HA/broker only.
  No automatic cloud uploads, no telemetry, no analytics.
- Simulated/test devices are never presented as real:
  inventory entries always carry a source label, and the
  product contains no fake devices at all (test fixtures
  exist only inside the automated test suite).

## Toggles (all OFF initially)

| Toggle | Effect |
|--------|--------|
| Home Assistant | REST/WS connection allowed |
| MQTT | broker connection + subscriptions allowed |
| LAN discovery | SSDP/mDNS probes allowed |
| Bluetooth scan | active BLE scans allowed (confirmation still required) |
| Zigbee reading | bridge-topic parsing in inventory |
| Matter detection | experimental presence checks |
| Camera grant | cameras unblocked (still confirmation-gated) |
| Device-status / automation notifications | desktop notifications |

## Data & history

- Live states are fetched on demand (CLI/GUI actions);
  Dayo keeps no shadow household database. The audit log
  (controls, scans, credential changes — never secrets or
  states) is your activity history: delete
  `~/.local/share/dayoos/smarthome/` to erase it.
- Favorites and integration config live in
  `~/.config/dayoos/smarthome.json` (0600) — no tokens.
- Discovery results are 'unverified' until you identify
  them; identifying is your organizing choice, recorded
  locally only.

## Indicators

Connection status (HA reachability/version, MQTT
configured/TLS, tool presence) is shown in Overview and
`dayo-home status/doctor`; every control shows its
target, risk, and outcome, including refusals.
