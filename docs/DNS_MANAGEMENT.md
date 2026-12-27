# DNS Management (Phase 25, §7)

Dayo ISO ships **no systemd-resolved**; NetworkManager
owns `/etc/resolv.conf` from per-connection settings.
Dayo therefore reads resolv.conf + NM device DNS and
writes DNS only as NM connection settings — the same
place plasma-nm writes. No resolver manager conflicts.

```sh
dayo-net dns status                      # resolv.conf + per-device NM DNS
dayo-net dns lookup example.com          # system resolver (getaddrinfo)
dayo-net dns set "Wired connection 1" --dns 1.1.1.1,9.9.9.9 --yes
dayo-net dns set "Wired connection 1" --auto --yes
dayo-net dns flush                       # only if resolvectl/nscd exists
```

## Privacy (stated in-product)

Custom DNS sends lookups to that operator (they can log
query patterns and filter domains); automatic DNS uses
your router/ISP resolver. **Dayo hardcodes no provider**
— examples above are placeholders for your choice.
DNS-over-TLS/HTTPS depends on resolver + tooling
support on the target (not bundled); the status output
says what is actually configured rather than implying
encryption. Cache flush reports honestly when no cache
service exists (glibc caches per-process; nothing to
flush).

Set operations snapshot prior connection settings first
(backup + rollback, like Ethernet). DNS validation is
strict `ipaddress` checking; invalid servers reject.
