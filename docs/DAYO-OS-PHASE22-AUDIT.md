# Phase 22 Audit — Smart Home & IoT Integration

Date: 2026-12-27. Branch: session branch `arena/3488905e-dayoos`
(Phase 21 in flight as PR #14; Phase 22 stacks onto it).

## §1 findings

- **No smart-home/IoT code exists** (grep-verified across all
  packages + docs; hits are unrelated words). Greenfield.
- Base: Debian 13 (trixie) primary, KDE Plasma, PyQt6 GUIs,
  Python 3.11+ libraries under
  `/usr/lib/python3/dist-packages`, `systemd`, XDG config/data,
  per-phase `dayoos-*` packages wired into both ISO lists.
- Reusable: Phase 9 `dayo_devices.engine` Bluetooth
  (sysfs adapters, `bluetoothctl` show/devices/scan with
  confirmation gate); Phase 17 `Assistant.ask/status_report`
  (read-only explanations); Phase 19 `notify.notify`
  (throttled, category-toggled desktop notifications) and
  Phase 19 health summaries; Phase 21 credential policy
  (Secret Service or memory-only, never plaintext files)
  and audit-log pattern; Phase 8 App Center real apt engine
  (`apt-cache` search / dpkg — no hardcoded catalog).

## Sandbox capability (evidence limits)

- Present: python3.11 stdlib (`http.client`, `ssl`,
  `socket`), `ss`, `ip`, curl/wget/ssh/openssl.
- Absent: `mosquitto*`, `avahi-browse`, `bluetoothctl`,
  `lsusb`, `dig`, `paho-mqtt`, `websockets` lib, BlueZ sysfs,
  Docker/QEMU. **Consequence**: MQTT 3.1.1 and the Home
  Assistant WebSocket API (RFC 6455) are implemented
  minimally over stdlib sockets/TLS and proven against
  local stub broker/server in tests. Real HA/Mosquitto/
  Zigbee2MQTT/Matter hardware interop = NOT TESTED.

## Architecture decisions

- New package `dayoos-smarthome` (`dayo_home`), CLI
  `dayo-home`, GUI *Dayo Smart Home Center*. No service or
  listener is started by Dayo code; everything connects
  only on explicit user action to user-configured
  endpoints. All toggles off by default.
- Home Assistant: REST (`http.client`, TLS-verified by
  default) + minimal WebSocket client (auth, subscribe to
  `state_changed`, areas/entity-registry commands, service
  calls). Bearer token in credential store only.
- MQTT: minimal 3.1.1 client (CONNECT w/ auth, SUBSCRIBE,
  PUBLISH QoS 0/1, PING), TLS + certificate verification,
  publish allowlist (never to unknown topics), HA MQTT
  discovery parsing, bounded reconnect.
- Safety classifier gates every control: locks / garage
  covers / alarm panels / climate & water-heater setpoints
  = confirmation-required; camera streaming/snapshot
  blocked without an explicit user grant. Engine + CLI
  enforce; AI intents cannot bypass.
- Automations/scenes: integrate with HA's engine (list,
  toggle, activate via services). Creating automations
  NOT IMPLEMENTED (HA has no stable REST CRUD; use HA UI).
- Zigbee: coordinator detection (USB/serial hints, labelled
  as hints) + Zigbee2MQTT-over-MQTT inventory/availability
  parsing; pairing guidance only — never auto-pair.
- Matter/Thread: EXPERIMENTAL presence detection only
  (tools/modules/interfaces); no commissioning claims.
- BLE: reuse Phase 9 (adapters, paired list, confirmed
  scan). Arbitrary BLE device control NOT IMPLEMENTED
  (manufacturer protocols; documented).
- Discovery: permission-gated; SSDP (headers only, no
  description fetch v1) + `avahi-browse` when present;
  manufacturer/model/IP only from real replies; MAC/
  firmware only when legitimately present in a reply.
- App Center (§14): Center *detects* optional deps
  (mosquitto/bluez via apt policy read-only) and guides to
  App Center search; never installs silently. Zigbee2MQTT
  is not a Debian package — documented manual install.
- Classification preview: IMPLEMENTED+TESTED (stubs):
  HA REST/WS, MQTT client, safety, intents, SSDP parse,
  settings/credentials/audit, CLI; IMPLEMENTED NOT
  HARDWARE-TESTED: GUI (compiled), BLE wrapper, avahi
  path; EXPERIMENTAL: Matter/Thread detection; NOT
  IMPLEMENTED: HA automation CRUD, Matter commissioning/
  control, BLE device control, Zigbee radio management.
