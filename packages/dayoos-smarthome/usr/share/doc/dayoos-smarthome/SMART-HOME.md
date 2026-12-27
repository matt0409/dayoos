# Dayo Smart Home (in-package pointer)

Optional smart-home/IoT integration for Dayo OS. Ships
**disabled and unconfigured**; Dayo operates no smart-home
cloud and starts no service. Full documentation in the
repository `docs/`:

- `SMART_HOME_OVERVIEW.md`, `HOME_ASSISTANT_INTEGRATION.md`
- `MQTT_INTEGRATION.md`, `MATTER_THREAD_SUPPORT.md`
- `ZIGBEE_SUPPORT.md`, `BLUETOOTH_IOT.md`, `DEVICE_DISCOVERY.md`
- `AUTOMATIONS_AND_SCENES.md`, `IOT_SECURITY.md`, `IOT_PRIVACY.md`
- `TROUBLESHOOTING.md`

```bash
dayo-home status                # honest configured/unconfigured state
dayo-home doctor                # tool presence for optional deps
dayo-home ha status             # Home Assistant (not configured by default)
dayo-home mqtt status           # MQTT broker (none by default)
```

GUI: **Dayo Smart Home Center**.
