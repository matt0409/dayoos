# Storage Center

`dayo-storage-center` shows storage truth from the kernel, never
simulations:

- **Volumes** — `os.statvfs()` per mount from `/proc/mounts`:
  device, mountpoint, fstype, total/used/free, read-only flag.
- **Disks & partitions** — `lsblk -J`: transport (SATA/NVMe/USB/
  SD/MMC/virtual), model, size, partitions with fstype, label,
  mountpoint, read-only state. HDD/SATA/NVMe/USB/SD/external and
  network mounts appear exactly as the kernel reports them.
- **Low-space warnings** — volumes under 10% free (or under
  1 GiB free) are flagged in the GUI status bar and via
  `dayo-files low-space`.
- **External-drive events** — mount/unmount changes appear on
  Refresh; Dayo does not run a watcher daemon. Actions:
  mount/unmount/eject via `udisksctl` when present (see
  `DISK_AND_PARTITION_MANAGEMENT.md`).

Tabs: Volumes, Disks & Partitions, Disk Health (SMART),
Storage Analyzer, Cleanup Center, Search Index, Network &
Cloud. Every tab reads live data on Refresh.

Health caveat: temperature/power-on hours/attributes appear
only when `smartctl`/`nvme` actually return them. Anything
unsupported reads **UNKNOWN** — Dayo never prints "healthy"
without readings (`SMART_DISK_HEALTH.md`).
