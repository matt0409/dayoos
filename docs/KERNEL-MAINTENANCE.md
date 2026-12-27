# Dayo Kernel & Driver Maintenance

The Kernel & Storage tab and `dayo-maintenance kernel`
inventory the kernel situation from real files:
`/boot/vmlinuz-*` + initrds, the running kernel (`uname -r`),
loaded module count (`/proc/modules`), DKMS third-party
modules, Device Manager GPU/driver facts, and pending
kernel upgrades from an `apt-get -s upgrade` simulation.

## Hard rules (enforced)

- The running/working kernel is **never removed** by Dayo
  tooling, and no alternate-good boot entry is deleted.
- Drivers are never auto-installed. Kernel/driver updates
  install through the Update Center/apt, which keeps the
  previous kernel's GRUB entry.
- Third-party (DKMS) modules are reported, and a mismatch
  (module built for a kernel that is not installed) is a
  compatibility warning — rebuilds (`dkms autoinstall`)
  run at install/update time by apt hooks, not silently
  by this tool.

## Compatibility warnings the tool raises

| Warning | Meaning / fix |
|---|---|
| `single-kernel` | Only the running kernel installed — a bad kernel update leaves no fallback entry. Install an additional `linux-image-*` or keep backups current. |
| `missing-initrd` (critical) | A `/boot/vmlinuz-*` has no initrd and will not boot. Reinstall: `sudo apt install --reinstall linux-image-<version>`. |
| `dkms-mismatch` | Out-of-tree module built for a kernel that is gone. Rebuild with `sudo dkms autoinstall`. |
| `running-not-in-boot` | Running kernel not found in `/boot` (live environment) — inventory is partial. |

## Working with kernels manually

```bash
dayo-maintenance kernel                       # full inventory JSON
ls /boot/vmlinuz-*                            # installed kernels
sudo apt install linux-image-amd64            # newer kernel via apt
sudo update-grub                              # refresh entries (keeps old kernels listed)
```

Removing old kernels is a manual apt operation
(`sudo apt autoremove` after confirming a newer kernel
boots) — with the single-kernel warning above in mind.

## Limitations

- Secure Boot module signing: Dayo does not sign kernels
  or DKMS modules; on Secure Boot systems, unsigned
  out-of-tree modules will refuse to load (kernel log
  explains). See KNOWN-LIMITATIONS.md (H2).
- Per-driver firmware is the distro's `linux-firmware`
  packages; Diagnostics explains firmware load failures.
