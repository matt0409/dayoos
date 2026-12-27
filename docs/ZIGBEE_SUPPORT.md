# Zigbee Support (via Zigbee2MQTT)

**Status: IMPLEMENTED BUT NOT HARDWARE-TESTED.** No
Zigbee coordinator or device exists in the build sandbox
where this was written; nothing here claims otherwise.

## What Dayo does

- **Coordinator candidate detection**: serial devices
  (`/dev/ttyUSB*`, `/dev/ttyACM*`) and USB VID:PID hints
  (TI CC2531 `0451:16a2`, SiLabs CP2102 `10c4:ea60`,
  WCH CH340 `1a86:7523`, FTDI `0403:6001`). Hints are
  labelled hints — a CP2102 is a UART chip, not proof of
  a coordinator.
- **Zigbee2MQTT bridge reading**: when your MQTT feed
  carries `<prefix>/bridge/devices` and
  `<prefix>/<name>/availability`, Dayo parses inventory
  (IEEE address, friendly name, model, vendor/definition)
  and availability into the inventory with source
  `zigbee2mqtt`.
- **Pairing guidance**: displayed in the Center and here.
  **Dayo never enables permit-join, never pairs unknown
  devices automatically, and sends no bridge config.**

## What Dayo does not do

- Run Zigbee2MQTT (it is a separate service you install
  per zigbee2mqtt.io; not a Debian package, not bundled).
- Manage the Zigbee radio, network keys, or OTA updates.
- Claim support for any device until tested with that
  device + a compatible coordinator.

## Flow (user-driven)

1. Install Zigbee2MQTT + plug in a coordinator (its docs).
2. Point Dayo's MQTT client at the same broker; enable
   Zigbee reading (Integrations → Zigbee2MQTT bridge
   reading).
3. Feed/observe bridge topics; devices appear in the
   inventory labelled by source.
4. Control devices through Zigbee2MQTT's own topics/HA
   integration as you configure them — Dayo's safety gate
   still applies to anything it executes.

Pairing: use Zigbee2MQTT's own interface, enable
permit-join there yourself, and put the device in pairing
mode per its manual.
