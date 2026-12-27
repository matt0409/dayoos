# Wi-Fi Management (Phase 25, §3)

```sh
dayo-net wifi status            # adapters (/sys) + radio (NM)
dayo-net wifi scan              # NM scan: SSID/BSSID/signal/security
dayo-net wifi saved             # saved connections (no secrets shown)
dayo-net wifi connect-saved HomeNet --yes
DAYO_WIFI_PW='…' dayo-net wifi connect HomeNet --password-env DAYO_WIFI_PW --yes
dayo-net wifi connect HiddenNet --hidden --password-env DAYO_WIFI_PW --yes
dayo-net wifi disconnect wlan0 --yes
dayo-net wifi forget HomeNet --yes
dayo-net wifi radio off --yes   # airplane-mode style
```

## Security rules (enforced)

- Saved-network passwords live in NetworkManager storage
  only; Dayo **never displays, stores or logs** them
  (connect-saved passes no password at all; audit/history
  record the SSID action only — tested).
- New-network connects warn that a CLI password travels
  in nmcli argv briefly (same-host process listings);
  prefer `--password-env` or plasma-nm's secret dialog
  (keyring). WPA passphrases validated 8–63 chars.
- Forget/disconnect/radio changes and new connects need
  explicit confirmation (current connection may drop).
  Dayo never auto-connects to unknown networks.

## Limits

Scan/connect/radio paths are fake-runner tested (argv +
parsers); live association, signal behaviour and hidden
SSID joining on real adapters/drivers are
**IMPLEMENTED BUT NOT HARDWARE-TESTED** (sandbox has no
wireless adapter or nmcli). Signal strength comes from
NM's scan reporting — driver-dependent.
