# Network Troubleshooting (Phase 25)

## “Why is my internet disconnected?”

```sh
dayo-net why-disconnected
dayo-net interfaces && dayo-net routes
dayo-net dns status && dayo-net diag all 127.0.0.1
```

Output separates **detected** (measured: interfaces
down, radio off, no default route, no DNS servers,
gateway ping loss) from **possible causes**
(unplugged cable, DHCP failure, gateway ICMP filtering,
VPN/firewall). Work the detected list first; hypotheses
must be verified, not assumed.

## Common cases

- **Wi-Fi visible, won’t connect**: radio state
  (`wifi status`), saved-network secret deleted?
  (re-enter via plasma-nm), WPA passphrase length,
  driver/firmware (Device Manager). 
- **Connected, no DNS**: `dns status` — empty
  resolv.conf means fix the connection’s DNS (DHCP
  auto or custom via `dns set`), not the app.
- **“Network unreachable”**: no default route →
  gateway/DHCP/static plan; re-check with
  `diagnostics.route_inspection`.
- **VPN breaks everything**: disconnect VPN, check DNS
  leak/routing guidance in `VPN_INTEGRATION.md`; kill
  switch is provider-side in v1.
- **Firewall lockout**: Security Center → Restore
  previous configuration (local session). Network
  Center deliberately cannot bypass this.
- **Slow throughput**: `monitor` samples + `diag ping`
  loss/RTT to gateway vs internet target; remember
  Wi-Fi signal/driver limits; speedtest server choice
  skews results (see `NETWORK_MONITORING.md`).

## Rollback for Dayo changes

Ethernet/DNS/MTU/route applies save backups under
`~/.local/share/dayoos/network/backups/` and return
`rollback_settings`; re-apply them (or restore DHCP)
and reactivate the connection. Advanced creations
return delete-connection rollbacks.

Still stuck: export `dayo-net status` + `why-disconnected`
JSON (no secrets included) for support.
