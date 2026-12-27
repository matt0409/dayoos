# Dayo Virtualization Center

Native virtualization, containers and sandboxes for
Dayo OS — real system tools only, capability-gated.

- **Virtual Machines** — libvirt/QEMU definitions and
  lifecycle (`virsh`), UEFI/BIOS, snapshots.
- **Containers & Images** — Podman-first (rootless),
  Docker fallback; digest-verified pulls.
- **Sandbox** — Bubblewrap profiles (readonly app,
  dev project, disposable, networked, Wine test).
- **Networks** — NAT/isolated by default; bridged only
  with explicit confirmation.
- **Storage** — qemu-img disks (qcow2/raw/vmdk/vhdx/
  vhd/vdi as the host tool supports).
- **Monitoring** — host metrics via Phase 27, VM and
  container metrics from the real runtimes.
- **Backup** — configurations via Phase 6; disk images
  with size warnings and SHA-256 verification.

Start with `dayo-virt caps` (or the Overview tab) to
see what this machine can actually do. Heavy tools
(qemu, libvirt, podman, bubblewrap) are optional
installs via App Center — see SETUP-HARDWARE.md.
