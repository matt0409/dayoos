# IoT Security

Smart-home control is physical-world control; Phase 22
treats it that way.

## Credential storage

- Home Assistant tokens and MQTT passwords live in the
  Secret Service (keyring) or process memory only.
  **Never** in `smarthome.json`, logs, audit entries,
  diagnostics, or process arguments (`ha set-token` uses
  a no-echo prompt; the GUI uses a password field).
  The audit recorder scrub-defensively drops any
  token/password/secret-shaped key.
- Tokens are revocable at HA (re-issue/delete long-lived
  tokens); locally via `ha clear-token`.

## Transport

- HA REST/WS and MQTT-over-TLS verify certificates by
  default (system trust store or configured CA file).
  Disabling verification is an explicit config choice
  that status output shows (`tls_verified: false`) —
  never silent.
- No Dayo listener exists to attack; no default
  public-facing service; no hidden remote access.

## Safety classifier (enforced in engine.control)

| Risk | Examples | Behaviour |
|------|----------|-----------|
| high | lock.lock/unlock, alarm arm/disarm, garage/door covers, water_heater/oven, climate setpoints, automation turn_off | explicit confirmation naming the exact target |
| medium | switches/plugs, generic covers, climate on/off, unknown domains | executed but risk shown; unknown domains default here, never low |
| low | lights, scenes, media players, scripts | executed directly |
| blocked | camera snapshot/stream/record without your camera grant; camera-media services generally | refused until you grant camera access (Integrations) — and still confirmation-gated after granting |

AI intents (§11) pass through the same gate; there is no
AI path around it, and no shell execution exists.

## Privileges

- Least privilege: the Center/CLI run as your user; no
  root, no polkit escalation is needed for normal control
  (HA/broker enforce their own auth). Bluetooth scans
  reuse Phase 9 (user-level bluetoothctl).
- Optional services (Mosquitto, Zigbee2MQTT, Avahi) are
  installed only via App Center/manual steps **you**
  initiate — never auto-installed or auto-enabled (§14).

## Security Center integration

Per-integration toggles (HA, MQTT, discovery, Bluetooth
scan, Zigbee reading, Matter detection), credential
backend status, audit log (controls, confirmations,
refusals, discovery runs, credential changes), camera
grant, and notification toggles surface in
Integrations + Activity & Security tabs and
`dayo-home status`. Smart-home actions respect Phase 14
firewall reality: outbound connections to your LAN
services follow your system firewall rules.
