# Dayo Smart Home Overview

Phase 22 adds an **optional** smart-home layer to Dayo OS:
the Dayo Smart Home Center (`dayo-smarthome` package) that
connects to services *you* run — your Home Assistant
instance, your MQTT broker (e.g. Mosquitto), Zigbee2MQTT
over that broker — plus Phase 9 Bluetooth, permission-
gated LAN discovery, and EXPERIMENTAL Matter/Thread
detection.

**Everything is off and unconfigured by default.** Dayo
operates no smart-home cloud, starts no service, opens no
listener, and invents no devices, addresses, or states.
Every device shown carries its source (Home Assistant,
MQTT discovery, Zigbee2MQTT, Bluetooth, LAN discovery
unverified) and reflects a live fetch at that moment.

## Status labels used in Phase 22

- **IMPLEMENTED AND TESTED** (against local stubs):
  Home Assistant REST + WebSocket clients, MQTT 3.1.1
  client (auth, TLS plumbing, subscribe/publish QoS 0/1,
  discovery parsing), safety classifier, intent resolver,
  SSDP parsing, credential/audit handling, CLI.
- **IMPLEMENTED BUT NOT HARDWARE-TESTED**: Smart Home
  Center GUI (compiled, never rendered — no PyQt6 here),
  Bluetooth via Phase 9 (bluetoothctl absent here),
  Avahi DNS-SD path (tool absent here).
- **EXPERIMENTAL**: Matter/Thread detection only.
- **NOT IMPLEMENTED**: Home Assistant automation CRUD,
  Matter commissioning/control, arbitrary BLE device
  control, Zigbee radio management/pairing by Dayo.

## Components

- `dayo_home` library: config, credentials (Secret Service
  or memory-only), audit, homeassistant (REST+WS), mqtt,
  safety, discovery, zigbee, matter, bluetooth_link,
  automations, engine.
- `dayo-home` CLI; Dayo Smart Home Center GUI.
- Reuses Phase 9 (Bluetooth), Phase 17 (read-only AI
  explanations), Phase 19 (notification conventions),
  Phase 21 (credential/audit policies), Security Center
  toggles (§10 — see `IOT_SECURITY.md`).

## Hard guarantees

- No device is controlled without passing the safety
  classifier; locks/garage covers/alarm panels/climate
  setpoints always require named, explicit confirmation;
  cameras are blocked until you grant camera access.
- No token or password is ever written to config files,
  logs, or diagnostics.
- MQTT publishing is allowlist-only (never unknown topics).
- Discovery runs only with your permission, on your LAN.
- AI intents (`dayo-home intent`) resolve against the real
  inventory, display the exact target, and cannot bypass
  the safety gate or run shell commands.
