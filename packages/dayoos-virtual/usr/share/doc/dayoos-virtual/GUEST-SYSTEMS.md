# Guest operating systems

`dayo-virt guests` lists Dayo's compatibility classes:

| Guest | Status | Notes |
|---|---|---|
| Dayo OS | Working | UEFI recommended |
| Debian / Ubuntu / Fedora | Working | live ISOs boot directly |
| Other Linux (amd64) | Working | virtio in-kernel |
| Windows | Partial | you supply licensed media + key; virtio-win drivers from Red Hat improve performance |
| BSD (FreeBSD/OpenBSD) | Experimental | installers boot; drivers vary |
| macOS | Unsupported | license terms + missing components |

Statuses describe QEMU/KVM compatibility classes, not
Dayo boot tests — "Verified" stays unused until a
guest actually boots on Dayo hardware. Windows guests
require your own legitimate Windows license and
installation media; Dayo provides neither.
