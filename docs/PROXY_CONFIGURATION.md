# Proxy Configuration (Phase 25, §9)

Two distinct surfaces — do not confuse them:

- **System (per-user)**: env script
  `~/.config/plasma-workspace/env/20-dayo-proxy.sh`
  (`http_proxy`, `https_proxy`, `all_proxy`, `no_proxy`)
  + KDE `kioslaverc [Proxy Settings]`, verified by
  read-back, effective next login. Only apps reading
  env/KDE settings honour it.
- **Per-connection**: NetworkManager `proxy.*` settings
  on a specific connection (manual http/https or PAC
  `auto` with `proxy.pac-url`) — travels with that
  connection and is honoured by NM-aware stacks.

```sh
dayo-net proxy system --http http://proxy.local:3128 \
    --no-proxy localhost,192.168.0.0/16 --yes
dayo-net proxy connection "Wired connection 1" \
    --pac http://proxy.local/wpad.dat --yes
```

## Credentials

Dayo **never persists proxy passwords**. URLs carrying
userinfo are rejected with guidance; enter secrets via
plasma-nm/NM secret storage. SOCKS must be `socks5://`.
URL/exclusion validation is strict; changes need `--yes`.

## Limits

Env/KDE writers and NM argv builders are tested (fake
KDE writer + fake runner). Whether a given app honours
system proxy is app-specific and **NOT HARDWARE-TESTED**
here; per-connection NM proxy is the reliable path where
supported.
