# Dayo OS Phase 29 Audit — Virtualization, Containers & Sandbox Environment

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos`
(session branch; PR #17 will stack on merged Phases
1–28) · Base: `main` @ PR #16 merge `615b5f1`.

## 1. Real stack (verified in-repo)

- **Base**: Debian 13 trixie, KDE Plasma, Qt6/PyQt6,
  Python 3 stdlib engines, DEB packaging; App Center
  (Phase 8) is the install path for optional components.
- **Phase 20 SDK**: templates/build/test/run/package
  ladder that Phase 29's Studio integration builds on.
- **Phase 28 Studio** (`dayo_studio`): confined
  workspace, supervised runs — the dev-environment
  export target (§12).
- **Phase 27 Diagnostics** (`dayo_diag.sysinfo`:
  `host_info`, `cpu_snapshot`, `load_average`,
  `net_rates`, `netdev_counters`) — host metrics source
  for §15 monitoring (delegated, labelled).
- **Phase 6 Backup** (`dayo_backup.engine.create_backup/
  list_backups/sha256_file`) — §16 delegate for VM/
  container config backups.
- **Phase 25 Network** (`dayo_net.engine.overview`) —
  host-network context for §10; virt networking never
  reconfigures NetworkManager silently.
- **Phase 17 AI** (`dayo_ai.engine.Assistant.ask/
  status_report`) — §13 consent-gated delegation.

## 2. Sandbox reality (probed 2026-12-27)

| Capability | Sandbox | Consequence |
|---|---|---|
| qemu-system-*, qemu-img, virsh, virt-install, podman, docker, bwrap, firejail, systemd-nspawn, wine | **all absent** | every engine is capability-gated structured-argv delegation; XML/argv builders + parsers are fixture/fake-runner proven; live execution NOT TESTED |
| /dev/kvm, vmx/svm flags, OVMF firmware | absent | KVM/UEFI detection must report honestly; no "hardware acceleration" claims |
| /dev/net/tun, `ip` tool | present | tap/bridge detection code paths exist |

## 3. Design decisions

1. **Libvirt-first VMs**: definitions stored as libvirt
   domain XML + a `vm.json` sidecar (our documented
   format) under `~/.local/share/dayoos/virtual/`.
   Lifecycle = `virsh` argv (session URI default);
   XML is generated with ElementTree (never string
   templates with user data). Pure-QEMU direct mode is
   NOT implemented — libvirt is the supported path,
   virt-manager-compatible by construction.
2. **Podman-first containers** (rootless where the host
   allows), Docker as detected fallback. Specs persist
   as documented JSON (export/import). Images are never
   auto-run; pull records digest+time for later verify.
3. **Bubblewrap-first sandbox**: argv built in Python,
   shown before launch; home is unbound by default;
   network unshared unless the profile says otherwise;
   env scrubbed of session secrets; disposable profiles
   use tmpfs and die with the session. Firejail is an
   alternative engine when present. Sandboxing ≠
   guarantee — stated in UI and docs.
4. **Exposure gates**: bridged networks, host networking,
   and published ports require explicit confirmation;
   volume binds are confined to the user's home/project
   (system paths refused); secret-shaped env keys need
   their own confirmation. Nothing runs as root from the
   GUI; privileged steps are named, never hidden.
5. **Optional-component ISO posture**: `dayoos-virtual`
   ships light (engine+GUI only). qemu/libvirt/podman/
   bubblewrap are `Recommends:` installed via App
   Center/apt on capable hardware — ISO stays lean, no
   conflicting daemons forced by default.
6. **Monitoring honesty**: host metrics delegate to
   Phase 27 sysinfo when importable; VM metrics parse
   real `virsh domstats`; container metrics parse real
   `podman/docker stats` JSON. Anything unmeasurable is
   reported `unavailable`, never estimated.
7. **Backup**: configs delegate to Phase 6
   `create_backup` when importable (labelled); disk-image
   copies warn/nginx-size first, verify SHA-256, refuse
   overwrites. Restore = re-define (confirm).
8. **AI**: local pattern explanations, resource
   recommender driven by real caps, container-config
   *text* generation. LLM only via Phase 17 with
   consent; AI never executes privileged commands.

## 4. Deliverables

Package `dayoos-virtual` (`dayo_virt` modules: proc,
config, audit, caps, guests, vms, disks, containers,
images, sandbox, networks, monitor, backup, studioenv,
aiassist, engine), CLIs `dayo-virt` + GUI
`dayo-virtualization-center` (Overview, Virtual
Machines, Containers, Images, Sandbox, Networks,
Storage, Monitoring, Activity), desktop+icon, debian
packaging, 12 docs, ~60 tests, ISO lists + SBOM +
Phase 16 counts (127→128 / 126→127).
