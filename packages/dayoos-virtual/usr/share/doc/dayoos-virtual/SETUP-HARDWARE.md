# Virtualization setup & hardware requirements

## What each feature needs

| Feature | Needs |
|---|---|
| VM hardware acceleration | CPU with Intel VT-x / AMD-V, KVM modules loaded, `/dev/kvm` accessible (user in `kvm` group) |
| VMs (any speed) | `qemu-system-x86` + `libvirt-clients` (+ `libvirtd` for the system URI; Dayo defaults to the per-user `qemu:///session`) |
| UEFI guests | `ovmf` firmware package |
| Containers | `podman` (preferred, rootless) or `docker` |
| Sandbox | `bubblewrap` (or `firejail`) + unprivileged user namespaces |
| Disks | `qemu-utils` (qemu-img) |

Check anytime: `dayo-virt caps`. The report probes
CPU flags, /dev/kvm, modules, firmware, tools, host
resources and (when virsh exists) libvirt reachability,
then prints per-feature verdicts with exact reasons.

## Installing

Via App Center (search the package names above) or
apt. Recommended resource headroom: leave ≥1 CPU core
and ≥50% RAM for the Dayo host desktop. Dayo refuses
allocations larger than total host RAM unless you
explicitly confirm oversize.

## If virtualization is unavailable

Software emulation (TCG) works without KVM but is
much slower; Dayo labels it as such and never claims
hardware acceleration. Containers/sandboxes may still
work via user namespaces even on hosts without VT-x.
