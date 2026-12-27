# Dayo OS Phase 13 — System Performance & Optimization: Report

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos` · New package:
`packages/dayoos-performance` (Dayo Performance Center) · Audit:
`docs/DAYO-OS-PHASE13-PERFORMANCE-AUDIT.md` · Guide:
`docs/PERFORMANCE-CENTER.md`

## 1. Performance features implemented

Native Performance Center (GUI `dayo-performance-center` + CLI
`dayo-perf`) on existing Dayo engines — no new monitoring stack:

- **10-tab dashboard**: Overview (incl. systemd-analyze boot
  analysis), CPU, Memory (PSI pressure when exposed), Graphics &
  Storage, Network, Battery & Thermal, Processes, Startup &
  Services, Profiles & Optimize, Diagnostics & Benchmarks.
- **Live rates** from `/proc` (stat, meminfo, diskstats, net/dev,
  per-process stat/status) and `/sys` (cpufreq, hwmon, thermal,
  power_supply, DRM) sampled over explicit windows (1–2 s CLI,
  5 s overview refresh timer that pauses off-tab). Static GPU/CPU
  info is **delegated to Phase 9 Device Manager** (`gpus()`,
  `cpu_info()`) — no duplicated PCI/renderer logic.
- **Startup Manager**: XDG autostart listing with per-user
  `Hidden=` overrides (system files never edited), systemd service
  listing, essential-service protection.
- **Power profiles**: power-saver/balanced/performance via
  power-profiles-daemon + hardware-aware recommendation (never
  auto-performance; power-saver suggested on worn batteries).
- **Diagnostics**: 9 evidence rules (PSI memory pressure, RAM+swap
  saturation, sustained CPU with top process named, disk saturation,
  thermal throttling suspect = high busy at low frequency ratio,
  ≥90/≥105 °C sensors, llvmpipe software rendering, worn battery,
  ≥5 s boot services, process sprawl) — explanations only, no
  automatic action.
- **Optimization catalog** (9 entries, each with
  what/why/risk/impact/reversal): power profile, disable autostart,
  disable user/system service, apt-cache clean, journal vacuum,
  thumbnail clean, KWin cosmetic-effects unload (session D-Bus),
  swappiness-review (recommendation-only). Applications are
  confirm-gated, pkexec for privileged ops, recorded in
  `~/.config/dayoos/performance.json` for one-click revert; system
  changes attempt a Phase 6 `/etc` config backup first.
- **Safe cleanup**: only regenerable caches (apt archives, journal
  aging, thumbnails) with size previews; user files, backups and
  app data are never touched.
- **Benchmarks**: idle CPU/RAM/process count, app-startup median,
  tmp storage throughput, boot times where available; JSON save +
  before/after compare with honest delta math.

## 2. Baseline measurements (sandbox dev host — NOT Dayo ISO results)

2 vCPU KVM guest, 3.85 GiB RAM, no swap: idle CPU ~0.5–1.0%,
RAM used ~300 MiB (7.6%), 80 processes, `/bin/true` startup median
~1.2 ms, tmpfs/overlay write ~440–705 MiB/s and read
~2800–3500 MiB/s across runs (variance itself is the lesson).
systemd-analyze present but bus unavailable → boot analysis
correctly reports unavailable; no cpufreq/hwmon/battery/DRM devices
exist here, so those readers are validated against synthetic sysfs
fixtures instead.

## 3. Before-and-after benchmarks

Harness exercised end-to-end (bench → save → compare). Two
consecutive identical-condition sandbox runs differed by
−33% idle CPU / −38% write throughput — **noise on a shared host**.
No optimization was applied between them (thumbnail cache was
0 B), and **no performance improvement is claimed**. Real
before/after requires booting a Dayo ISO twice on the same host/VM
(before/after an applied, recorded optimization) — the tooling and
compare format are ready for exactly that.

## 4. CPU optimization results

Monitoring + frequency/governor/driver reporting implemented;
throttling-suspect diagnostic implemented. No frequency forcing,
no voltage changes. Actual CPU behavior change on Dayo hardware:
**not measured** (no Dayo boot in sandbox).

## 5. RAM optimization results

Memory/pressure/swap analysis implemented; swappiness is
**recommendation-only by policy** (§4 of the brief) — the engine
contains no kernel-setting writes, and a test pins that behavior.
No RAM-clearing anywhere. Effect: **not measured** (to be measured
on host boots).

## 6. GPU optimization results

Vendor/driver/renderer/busy/VRAM reporting (reusing Device
Manager); software-rendering diagnostic; session-only KWin
cosmetic-effects unload with reload revert. No driver forcing.
Renderer/busy values on real Dayo hardware: **not measured**.

## 7. Boot time results

`systemd-analyze time/blame` parsing implemented and unit-tested;
slow-service diagnostics (≥5 s) implemented. Sandbox has no boot
to analyze (honest "unavailable"). Dayo boot numbers: **pending
first host ISO boot** (Phase 12 gate still open).

## 8. Power management features

Battery capacity/status/health/time-to-empty/cycles from
power_supply sysfs; AC detection; powerprofilesctl current/get/set
with previous-value recording and revert; hardware-aware
recommendation. Battery health is reported, never promised to
improve. Screen-brightness control intentionally not implemented
(desktop-environment owned; out of safe scope here).

## 9. Files created and modified

Created: `packages/dayoos-performance/` (engine 1050+ lines, CLI,
GUI, debian/, desktop entry, SVG icon, polkit policy, shipped
guide, 32 tests), `build/hooks/97-performance-defaults.sh`,
`docs/DAYO-OS-PHASE13-PERFORMANCE-AUDIT.md`,
`docs/PERFORMANCE-CENTER.md`, this report.
Modified: `build/build.sh` (strip regex += performance),
`build/packages.trixie.list` + `build/packages.resolute.list`
(+dayoos-performance, +power-profiles-daemon, +mesa-utils),
`.github/workflows/build-iso.yml` (perf test step), `README.md`,
architecture plan.

## 10. Dependencies added

ISO lists: `dayoos-performance`, `power-profiles-daemon`,
`mesa-utils` (glxinfo for renderer detection). Package Depends:
python3, python3-pyqt6, dayoos-devices, dayoos-backup,
power-profiles-daemon, mesa-utils, libglib2.0-bin (gdbus for KWin
effects). Everything optional degrades to honest "unavailable".

## 11. Security safeguards

Confirm-required engine API for every mutation; CLI `--yes` gate
(refusal exits 1, tested); GUI confirmation dialogs showing
what/why/risk/impact before applying; pkexec + polkit action
`org.dayoos.performance.manage` for privileged ops; essential
services refused by name/prefix (incl. all `dayoos-*`); unit-name
injection rejected by regex; no shell string interpolation (argv
lists only); Phase 6 backup attempted before system changes;
every application recorded with previous value for revert;
diagnostics never kill or change anything; no secrets handled.

## 12. Test results

**167/167 green**: backup 25, live 10, compat 18, appcenter 18,
devices 20, installer 15, updates 20, performance 32 (parsers,
fake-/proc+/sys readers, diagnostics rules, protection/interception
guards, apply/revert round-trips, catalog completeness, benchmark
math, CLI smoke), release-tools 9. GUI validated by py_compile +
symbol audit (no PyQt6 in sandbox to run it — same limitation as
Phases 8–12 GUIs). CLI smoke: overview/cpu/memory/processes/
diagnostics/clean real output; autostart disable/enable round-trip
verified in a temp home.

## 13. ISO integration status

Wired like all Dayo components: meta-package auto-built by
`build.sh` glob, both distro lists updated, strip-regex updated,
hook 97 enables power-profiles-daemon (balanced default; no
swappiness touching), CI test step added. No ISO was built (no
Docker in sandbox — Phase 12 blocker unchanged), so installed-boot
behavior of the new package is **code-verified, not boot-verified**.

## 14. GitHub branch and commit IDs

Branch `arena/3488905e-dayoos` (platform-fixed; §19's separate
branch overridden by session constraints). PR #8 (Phase 12) merged
to main (`0ea5e49`). Phase 13 commit hash in the PR. No force-push,
no release published.

## 15. Known limitations

- No Dayo ISO boot/install evidence yet (sandbox: no Docker/QEMU);
  all optimization *effects* unmeasured until host boots exist.
- GPU busy%/VRAM depend on driver sysfs exposure (amdgpu yes,
  Intel/NVIDIA often partial → honest `n/a`).
- KWin effects unload is session-scoped (by design, reversible);
  persistent effect disabling via kwinrc was deliberately not
  guessed at.
- Battery/thermal/cpufreq absent in VMs typically; fixtures prove
  parsers, hardware proves values later.
- GUI unrun (no PyQt6/display in sandbox); patterns mirror the
  Phase 11 GUI after its worker-thread fixes.

## 16. Recommended next phase

**Phase 14 candidate: first-boot experience & Dayo defaults
integration** (welcome/first-run, default profile selection on
install, autostart hygiene shipped in the image) — or, more
valuable still, a **host verification sprint**: build the ISO on a
capable host, boot UEFI+BIOS, and record the first real
boot/install/performance numbers this project has ever had.
Either way, stopped here for approval.
