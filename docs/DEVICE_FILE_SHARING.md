# Device-to-Device File Sharing

Dayo-to-Dayo LAN sharing (its own small protocol; not
wire-compatible with LocalSend or KDE Connect). Nothing
listens until you start a receiver; nothing is exposed
to the internet by Dayo code.

## Protocol

1. **Discovery**: UDP broadcast probe/announce on port
   53317, filtered to Dayo protocol replies; your own
   device is excluded.
2. **Pairing**: the receiver displays a 6-digit code; the
   sender enters it. Codes are compared constant-time.
3. **Acceptance**: the receiving user explicitly accepts
   or rejects each offer (files, clipboard, notification,
   health-request). A wrong code is rejected before the
   prompt matters.
4. **Transfer**: files stream over TCP with per-file
   SHA-256 verification; corrupt transfers are discarded
   and reported, never kept silently.
5. **Safety**: filenames are basename-sanitised (no path
   traversal; `../../etc/passwd` arrives as `passwd`
   inside your chosen folder), collisions get `-N`
   suffixes, and received files are **never executed**.

```bash
dayo-cloud share discover
dayo-cloud share receive --dest ~/Downloads          # shows pairing code
dayo-cloud share send 192.168.1.20 53318 123456 ~/photo.jpg
```

## Side channels (same paired channel)

- **Clipboard** (text only): requires the receiving
  device's toggle AND passes the sensitive-content
  classifier — passwords, tokens, private keys and card
  numbers are refused. See `CLOUD_PRIVACY.md`.
- **Device notifications**: toggle-gated, stored in a
  local inbox (`engine.inbox()`), shown in Cloud Manager.
- **Health requests**: see `REMOTE_ACCESS.md`.

## Trust management

Successful transfers record the peer in your device
registry with a real last-seen time. Unpair to forget a
device. All offers, acceptances, and rejections are
audit-logged.

## Limits

- Max file size 2 GiB per file; loopback/LAN only by
  configuration (bind host is your choice at receiver
  start).
- Cross-device LAN behaviour beyond loopback is
  **NOT TESTED** in the build sandbox (no second host);
  the protocol is fully tested over loopback.
