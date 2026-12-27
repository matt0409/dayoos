# Game Streaming & Remote Play

## What's detected

- **Sunshine** (host): binary + `~/.config/sunshine/
  sunshine.conf` presence. The center reports whether a
  port is configured and whether web-UI credentials exist —
  values are never printed. Missing credentials produce an
  explicit warning.
- **Moonlight** (client): binary detection.
- **Steam Remote Play**: needs Steam; toggled inside
  Steam's own settings only.

## Safety rules (enforced by design)

- Dayo Gaming **never starts these services**, never opens
  ports, never edits firewall rules or streaming configs.
- Keep Sunshine on your **LAN**. Pairing codes and the
  web-UI password authenticate clients — set them before
  use. Do not port-forward Sunshine/Moonlight to the
  public internet without understanding the exposure;
  prefer a VPN (e.g. Tailscale/WireGuard of your choice)
  for off-LAN access.
- The Phase 14 firewall stays exactly as you configured
  it; gaming wants do not weaken it.

## Configuration

Quality/resolution/framerate/controller forwarding live in
Sunshine/Moonlight themselves (their GUIs/configs). The
Gaming Center link-outs go to their own settings — see
the Streaming & Gaming Mode tab status lines for what's
installed on this machine.

## Status

Detection + guidance implemented and unit-tested with
fixture configs/stub binaries. No live streaming session
has been run (host item).
