# Virtual machines

Definitions are libvirt domain XML (`domain.xml`) plus
a Dayo sidecar (`vm.json`, format `dayo-vm` v1) under
`~/.local/share/dayoos/virtual/machines/<name>/`.
Lifecycle runs `virsh` against `qemu:///session` by
default (no root, no system daemon required).

```sh
dayo-virt vm-create debian-test --guest debian \
  --vcpus 2 --ram 2048 --disk 20 --iso ~/debian.iso
dayo-virt vm-start debian-test
dayo-virt vm-pause debian-test   # suspend
dayo-virt vm-resume debian-test
dayo-virt vm-shutdown debian-test
dayo-virt vm-list
```

- **Create**: wizard in the GUI or flags above.
  Oversized RAM is refused unless `--oversize-ok`.
  Existing disk images are never overwritten.
- **Import**: `dayo-virt vm-import-xml <file>` adopts
  an existing libvirt XML (e.g. from virt-manager).
- **Snapshots**: `vm-snapshot-create/list/revert/
  delete` via libvirt (needs qcow2 disks; delete
  confirms).
- **Delete**: `vm-delete <name> --yes` undefines the
  domain; the disk image is kept as *unused* unless
  `--remove-disks` is given.
- **USB passthrough**: not exposed by Dayo's wizard —
  add devices in virt-manager or by editing the XML;
  Dayo never auto-shares host USB.
- **Display**: SPICE (loopback-only listen) or VNC
  (loopback autoport) or none (headless). Connect with
  `spicy`/`virt-viewer` or your VNC client.
