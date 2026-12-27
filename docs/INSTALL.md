# Installing DAYO OS

## What you need

- A DAYO OS ISO (`dayoos-*.iso`) — from the
  [Releases page](https://github.com/matt0409/dayoos/releases)
- A USB stick, **8 GB or larger** (everything on it will be erased)
- A PC, laptop, or ARM device (Raspberry Pi 4/5, ARM laptop, SBC)

## 1. Verify your download (optional but recommended)

```bash
sha256sum -c SHA256SUMS
```

## 2. Write the ISO to USB

**Windows** — use [Rufus](https://rufus.ie/) (DD mode) or
[Ventoy](https://www.ventoy.net/) (copy the ISO onto the stick).

**Linux / macOS:**

```bash
# find your stick (check the size carefully!)
lsblk

sudo dd if=dayoos-*.iso of=/dev/sdX bs=4M status=progress && sync
```

> ⚠️ `/dev/sdX` must be the **whole stick**, not a partition. This erases it.

## 3. Boot from USB

1. Plug the stick in and restart.
2. Press the boot-menu key during startup — usually `F12`, `F8`, `Esc`,
   or `F2` (varies by brand).
3. Choose the USB stick (UEFI entry; a legacy BIOS entry also exists on x86_64 — see Known Limitations: first hardware boot verification is still pending).
4. At the DAYO OS menu:
   - **Try DAYO OS** — live session, nothing is changed on your disk.
   - **Install DAYO OS** — straight into the installer.
   - **Safe graphics** — if the screen is black, try this one.

## 4. Install

The Calamares installer walks you through:

1. **Language & keyboard** — pick yours (English, Filipino, and more).
2. **Timezone** — defaults to Asia/Manila; change as needed.
3. **Users** — create your account (this is your real password).
4. **Disk** — *Erase disk* (recommended for a fresh install) or
   *Alongside* for dual-boot. **Back up anything you want to keep!**
5. **Summary → Install** — takes 5–15 minutes depending on the device.

## 5. Finish

When it says *Done*, restart, remove the USB stick, and boot into DAYO OS.
Welcome to your new desktop! 🎉

## Troubleshooting

| Problem | Fix |
|---|---|
| Stick doesn't appear in boot menu | Try another USB port (USB 2.0), or disable "Fast Boot" in BIOS |
| Black screen at boot | Choose **Safe graphics** (nomodeset) |
| Wi-Fi not working | Reboot once; firmware loads on first boot. Check `dmesg \| grep -i firmware` |
| Secure Boot blocks the stick | DAYO OS ships a signed shim (via Debian) and is designed to boot with Secure Boot **on** — leave it enabled and do not disable it as a workaround. If firmware blocks the stick, update the firmware, try another USB port/entry, and see Known Limitations (first Secure Boot boot test pending) |
| Installer doesn't see the disk | Boot with **Safe graphics**, or check the disk in `gparted` from the live session |
