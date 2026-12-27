# Bluetooth & BLE IoT Support

**Status: IMPLEMENTED BUT NOT HARDWARE-TESTED** (no
adapter or `bluetoothctl` in the build sandbox).

Dayo reuses Phase 9 Device Manager's Bluetooth stack
(`dayo_devices`): sysfs adapter detection,
`bluetoothctl show/devices/scan`. Smart Home Center adds:

- Adapter/-powered/tool status shared with Device Manager.
- Paired-device list (address + name as BlueZ reports).
- Active BLE scans only with BOTH the Smart Home Bluetooth
  toggle (`bluetooth.enabled`) and an explicit confirmation
  (Phase 9's own gate applies too); scans are audit-logged.

## Limits (honest)

- **Arbitrary BLE device control: NOT IMPLEMENTED.**
  BLE IoT devices overwhelmingly speak manufacturer-
  specific GATT profiles; Dayo does not invent protocols
  or bypass device authentication/pairing.
- Supported path for BLE devices: expose them via Home
  Assistant (its Bluetooth integration) or vendor-supported
  bridges, then control them through HA with the safety
  gate applied.
- Wi-Fi IoT devices likewise go through supported
  integrations (HA cloud/local APIs you authorize), never
  undocumented-protocol probing by Dayo.
