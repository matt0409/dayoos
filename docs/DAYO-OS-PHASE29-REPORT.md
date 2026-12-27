# Dayo OS Phase 29 Report — Virtualization, Containers & Sandbox Environment

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos`
(new PR from this branch; base includes merged
Phases 1–28 via PR #16 merge `615b5f1`) ·
Implementation commit `5173dee` · Audit:
`docs/DAYO-OS-PHASE29-AUDIT.md`.

**Overall Dayo OS release status: NOT READY**
(unchanged: C1 no ISO/boot evidence, C2 GUIs never
rendered, H1–H3 unverified).

## Delivered: `dayoos-virtual`

`dayo_virt` engine (proc, config, audit, caps, guests,
vms, disks, containers, images, sandbox, networks,
monitor, backup, studioenv, aiassist, engine) +
`dayo-virt` CLI + `dayo-virtualization-center` GUI
(Overview, Virtual Machines, Containers, Images,
Sandbox, Networks, Storage, Monitoring, Activity) +
desktop/icon + debian packaging + 12 docs + 89 tests.
**Full regression: 891/891** (802 prior + 89 new).

### What is real (proven in-sandbox)

- **Capability detection runs for real**: CPU flags,
  /dev/kvm state, KVM modules, user namespaces, OVMF
  firmware, 14-tool presence, host resources, bounded
  libvirt probe. Sandbox verdict (correct): VMs/
  containers/sandbox unavailable with 4 precise reasons.
- **VM definitions**: ElementTree-generated libvirt XML
  (parses; BIOS/UEFI-SPICE/NAT/ISO variants asserted),
  `vm.json` sidecars, resource headroom warnings from
  real host numbers (the sandbox's own 19.2 GiB free
  disk correctly triggered a warning in live CLI use),
  oversize refusal, no-overwrite disk rules, lifecycle
  argv (start/suspend/resume/shutdown/reboot/destroy)
  fake-runner proven, snapshots create/list/revert/
  delete, XML import, disk-retaining deletes (disk moved
  to unused pool, test-proven).
- **Containers**: runtime preference logic, argv builder
  (env/volumes:ro/network/publish/memory), secret-env
  and exposure gates, volume confinement to home,
  ps/inspect/logs/top parsing, rootless detection,
  spec export/import.
- **Images**: pull records digest at pull time; verify
  detects drift (test-proven both ways); inspect
  provenance labels + untrusted warning; history.
- **Sandbox**: Bubblewrap argv builder per profile
  (home hidden/tmpfs/project-bound, --unshare-net,
  --die-with-parent, env scrub of SSH/GPG/D-Bus),
  bind confinement, supervised sessions with scratch
  cleanup, Wine-profile gating, Firejail fallback argv.
- **Networks**: NAT/isolated/bridged XML generation,
  bridged-exposure confirmation gate, `ip -j link`
  bridge detection parse.
- **Monitoring**: host snapshot delegated to Phase 27
  `dayo_diag.sysinfo` (labelled, /proc fallback);
  `virsh domstats` and runtime `stats` parsers
  fixture-proven; unavailable stated plainly.
- **Backup**: Phase 6 `create_backup` delegation with
  local fallback, SHA-256 manifests, disk-size
  confirmation gate, overwrite refusal, verify, restore
  plan (define-only).
- **Studio integration**: Containerfile + `dayo-dev.json`
  spec export into Phase 28 projects (refuses arbitrary
  dirs; no secrets written).
- **AI**: local error classification, caps-driven
  resource recommendation, container-config generation,
  network/sandbox explainers; LLM only via Phase 17
  with consent.

Bugs found by tests and fixed in-phase: virsh-list
column order (Id/Name/State, `-` ids for inactive),
domstats name quoting, create-flow firmware resolution
ordering, delete-disk retention semantics.

## Status labels

| Area | Status |
|---|---|
| Capability detection | IMPLEMENTED (live-probed) |
| VM XML/sidecar management + creation wizard math | IMPLEMENTED |
| VM lifecycle/snapshots (libvirt present) | PARTIALLY IMPLEMENTED — argv proven; live boot NOT TESTED (no tools/KVM here) |
| Guest registry | IMPLEMENTED (guidance; "Verified" unused) |
| Containers/images (Podman/Docker present) | PARTIALLY IMPLEMENTED — builders/parsers/gates proven; live runs NOT TESTED |
| Sandbox (Bubblewrap present) | PARTIALLY IMPLEMENTED — argv proven; live isolation NOT TESTED |
| Virtual networks (libvirt present) | PARTIALLY IMPLEMENTED — XML/gates proven; live define NOT TESTED |
| Disks (qemu-img present) | PARTIALLY IMPLEMENTED — argv/refusals proven; live ops NOT TESTED |
| Monitoring integration | IMPLEMENTED (host live; VM/container parsers fixture-proven) |
| Backup integration | IMPLEMENTED (Phase 6 delegation + verified copies exercised locally) |
| Studio dev-environment export | IMPLEMENTED |
| AI assistance (local) | IMPLEMENTED |
| AI LLM path | PARTIALLY IMPLEMENTED (consent-gated; no provider here) |
| USB passthrough / shared folders / clipboard wizard | NOT IMPLEMENTED (XML/virt-manager territory; documented) |
| Registry search | NOT IMPLEMENTED (pull-by-reference only) |
| GUI | IMPLEMENTED BUT NOT HARDWARE-TESTED (compile-checked) |
| ISO integration | IMPLEMENTED (128/127; heavy tools stay Recommends) |
| ISO boot / fresh-install with virt stack | NOT TESTED |

## Dependencies introduced

Optional (Recommends, via App Center/apt): qemu-system-x86,
qemu-utils, libvirt-clients, podman, bubblewrap, ovmf.
Hard deps stay light: python3, python3-pyqt6,
dayoos-diagnostics, dayoos-backup — the default ISO
does not grow by gigabytes.

## Verification evidence

- `dayoos-virtual` 89/89; regression **891/891**
  (Phase 16 counts 128/127 pass inside tools suite).
- Live CLI: `caps` honest verdicts; `vm-create` writes
  parseable domain XML + sidecar with real resource
  warnings; `sandbox-plan` prints argv without launching;
  `ai-recommend windows` sizes from live host caps;
  `studio-env` writes Containerfile+spec into a project.
- Secret sweep clean; binaries 100755.

## Recommended next phase

Phase 30 per roadmap — or, higher leverage: a capable-
host smoke test (ISO boot + GUI render + one real VM/
container/sandbox run), which would retire C1/C2
evidence gaps that no sandbox phase can.
