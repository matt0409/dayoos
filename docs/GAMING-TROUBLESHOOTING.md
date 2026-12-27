# Gaming Troubleshooting

Start with `dayo-gaming doctor` — it aggregates runtimes,
library, graphics, controllers and tools without secrets.

## Game not in library

Steam games appear after Steam has installed them
(`appmanifest_*.acf`). Desktop entries appear when their
`.desktop` files exist. Custom entries: add via the
Library tab or `dayo-gaming add-game NAME -- /path/cmd`.
"Not on disk" rows are stale manifests — reinstall/repair
via the launcher.

## Steam/Proton not detected

Install Steam (App Center/upstream), launch once, sign in.
Proton builds show under Runtimes after Steam creates
`compatibilitytools.d` or you extract a GE-Proton there.

## Compatibility says "Not tested"

That's the honest default. Look up on ProtonDB (enable in
config), or record your own result after playing:
Compatibility tab → name + label → "Record my result".
Anti-cheat/DRM blocks are common causes — check the
entry's problems field and the game's ProtonDB page.

## Vulkan missing / software rendering

Graphics tab lists ICDs; llvmpipe-only means install the
vendor Mesa package (`mesa-vulkan-drivers`) or the correct
NVIDIA driver via Device Manager guidance. Reboot/relogin
after driver changes.

## Controller invisible

USB: replug, check `lsusb`. Bluetooth: re-pair in
Settings. Battery blank = kernel doesn't expose it for
that device. Test with `jstest`/`evtest` when installed.

## Lag / latency

Gaming network diagnose (`dayo-gaming network`) measures
real ping loss/average; wired Ethernet and Wi-Fi placement
matter more than toggles. DNS/firewall are shown read-only
— changes belong in Settings/Security Center.

## Gaming Mode restore

If restore fails (e.g. profile tool missing), the recorded
state stays intact; fix the cause (install
power-profiles-daemon) and restore again. Nothing else was
changed by Gaming Mode.

## Audio in games

PipeWire default device: Settings → Audio. The Gaming
Center does not reroute audio.
