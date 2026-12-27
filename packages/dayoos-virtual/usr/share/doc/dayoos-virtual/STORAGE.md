# Virtual storage

Disks are managed with `qemu-img` (when installed):

```sh
dayo-virt disk-create ~/vm/disks/data.qcow2 50 --format qcow2
dayo-virt disk-info ~/vm/disks/data.qcow2
dayo-virt disk-check ~/vm/disks/data.qcow2
dayo-virt disk-resize ~/vm/disks/data.qcow2 80 --yes
dayo-virt disk-convert ~/old.vmdk ~/new.qcow2 --format qcow2
dayo-virt disk-unused
```

Formats: qcow2 (default, snapshots), raw, vmdk,
vhdx, vhd, vdi — actual availability follows your
qemu-img build (`disk-create` errors honestly when a
driver is missing). VDI import/export can be lossy
for advanced features; Dayo does not claim parity
beyond what qemu-img reports.

Rules: existing images are never overwritten without
explicit flags; resize confirms (shrinking can
corrupt guest filesystems — enlarge the guest OS
afterwards); disks kept from deleted VMs appear in
`disk-unused` instead of vanishing.
