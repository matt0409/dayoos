# Dayo Performance Center

Dayo Performance Center (`dayo-performance-center`, CLI: `dayo-perf`)
is a native monitoring and safe-optimization tool. Every number it
shows is measured live from Linux interfaces (`/proc`, `/sys`,
`systemd-analyze`, `power-profiles-daemon`) — there are no invented
scores and no fake "boost" buttons.

## Tabs

- **Overview** — CPU model, RAM/swap, load, frequency/governor,
  hottest sensor, battery, GPU/renderer, current power profile and
  the recommended one for your hardware. Boot analysis runs
  `systemd-analyze time/blame` on demand and names slow services.
- **CPU** — measured busy % over a 1 s sample (never a guessed
  percentage) plus per-policy frequency, governor and driver.
- **Memory** — used/available/cache, swap, and kernel memory
  pressure (PSI) when exposed. Cache is not waste; Dayo never
  clears it aggressively.
- **Graphics & Storage** — GPU vendor/driver from Device Manager,
  busy % and VRAM where the driver exposes them, GL renderer (so
  software fallback like llvmpipe is visible), live disk read/write
  rates and busy %, and regenerable-cache sizes.
- **Network** — per-interface RX/TX rates sampled from
  `/proc/net/dev`. It never changes DNS or routes.
- **Battery & Thermal** — capacity, status, estimated health
  (full-charge vs design capacity), time-to-empty, cycles, and
  every temperature sensor the firmware exposes. VMs often expose
  none of these; "not exposed" is shown honestly.
- **Processes** — top CPU/RSS consumers from a measured sample.
  Performance Center never kills processes automatically.
- **Startup & Services** — autostart entries (per-user overrides
  only; disabling writes `Hidden=true` to
  `~/.config/autostart/`, system files are never edited) and
  systemd services. Essential units (systemd core, D-Bus, polkit,
  NetworkManager, sddm, graphical session essentials, all `dayoos-*`
  core services, cron, ssh, …) are **protected and cannot be
  disabled** here. System-service changes ask for administrator
  authentication (pkexec) and attempt a Dayo Backup `/etc` snapshot
  first.
- **Profiles & Optimize** — power profiles (Power Saver / Balanced
  / Performance via power-profiles-daemon; no overclocking, no
  voltage changes) and the optimization catalog. Every catalog
  entry explains what it changes, why, the risks, expected impact
  and how to reverse it. Applied changes are recorded in
  `~/.config/dayoos/performance.json` and can be reverted from the
  same tab. Cache cleanups (apt cache, journal aging, thumbnails)
  only ever delete regenerable data.
- **Diagnostics & Benchmarks** — rule-based findings (memory
  pressure, sustained high CPU with the top process named, saturated
  disks, slow boot services, thermal throttling suspects,
  software-rendering detection, worn battery) with explanations.
  Benchmarks measure idle CPU/RAM, app startup (median of runs),
  tmp storage throughput and boot times where available; save
  before/after JSON runs and compare like-for-like.

## Deliberate non-features (by design)

- No `vm.swappiness` or other kernel memory tuning (the catalog
  entry is recommendation-only; tuning is workload-specific and
  unvalidated generic advice can hurt).
- No process killing, no "RAM cleaner", no registry-style tweaks.
- No forced GPU drivers or frequencies; driver guidance lives in
  Device Manager → Driver Center.
- Battery *health* cannot be improved by software; the tool
  reports it and recommends Balanced/Power Saver when appropriate.

## CLI essentials

```bash
dayo-perf overview --boot
dayo-perf cpu --seconds 2
dayo-perf diagnostics
dayo-perf optimize list
dayo-perf optimize show disable-system-service
dayo-perf optimize apply power-profile --param profile=balanced --yes
dayo-perf optimize revert power-profile --yes
dayo-perf clean preview
dayo-perf bench --label before --save before.json
dayo-perf bench-compare before.json after.json
```

Mutations always require `--yes` (CLI) or an explicit confirmation
dialog (GUI) and are refused with a clear message otherwise.
