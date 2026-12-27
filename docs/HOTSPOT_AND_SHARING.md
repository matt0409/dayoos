# Hotspot & Connection Sharing (Phase 25, §14)

```sh
dayo-net hotspot capability
DAYO_HS_PW='…' dayo-net hotspot start MyAP --password-env DAYO_HS_PW --yes
dayo-net hotspot stop --yes
```

Dayo **never claims hotspot works without proof**:
capability requires a detected wireless adapter +
NetworkManager, and AP mode is confirmed when `iw`
output shows it; otherwise status is `unknown` and the
start attempt (explicit confirmation) may fail honestly
with nmcli's error. Many USB adapters/drivers lack AP
mode — the report says so instead of bluffing.

Security defaults: WPA2 passphrase enforced (8–63
chars) when a password is given; omitting it creates an
**open** hotspot with a loud warning. Passwords go to
NetworkManager only — never logged/stored by Dayo
(tested). Connected-device lists are not authoritative
in v1: `neighbors` shows the observed ARP/NDP table
labelled as indicative; lease/client truth depends on
NM's DHCP state.

USB tethering/Ethernet sharing beyond NM hotspot are
adapter/OS-dependent and **NOT IMPLEMENTED** as Dayo
features in v1 (use NM/plasma-nm sharing where your
hardware supports it). Live AP-mode operation is
**IMPLEMENTED BUT NOT HARDWARE-TESTED** here (no
wireless adapter/AP-capable driver in sandbox).
