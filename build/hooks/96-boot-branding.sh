#!/bin/bash
# Boot experience: Plymouth splash prepared, diagnostics preserved.
# - plymouthd defaults to the spinner theme when available (fallback:
#   distro default). ESC during splash still shows boot messages.
# - dracut gains the plymouth module so the splash runs in initramfs.
# - The Dayo wallpaper (copied by build.sh before squash) is installed.
set -euo pipefail

if [ -d /usr/share/plymouth/themes/spinner ]; then
    mkdir -p /etc/plymouth
    printf '[Daemon]\nTheme=spinner\nShowDelay=0\n' > /etc/plymouth/plymouthd.conf
fi

mkdir -p /etc/dracut.conf.d
if ! grep -qs 'plymouth' /etc/dracut.conf.d/dayo-boot.conf 2>/dev/null; then
    printf '%s\n' 'add_dracutmodules+=" plymouth "' > /etc/dracut.conf.d/dayo-boot.conf
fi

if [ -f /usr/share/backgrounds/dayoos-wallpaper.png ]; then
    chmod 644 /usr/share/backgrounds/dayoos-wallpaper.png || true
fi
