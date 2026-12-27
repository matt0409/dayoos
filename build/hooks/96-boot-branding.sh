#!/bin/bash
# Boot experience: Plymouth splash prepared, diagnostics preserved.
# - plymouthd defaults to the spinner theme when available (fallback:
#   distro default). ESC during splash still shows boot messages.
# - the plymouth package's initramfs-tools hook runs automatically when
#   the live initrd is generated, so the splash can run in initramfs.
# - The Dayo wallpaper (copied by build.sh before squash) is installed.
set -euo pipefail

if [ -d /usr/share/plymouth/themes/spinner ]; then
    mkdir -p /etc/plymouth
    printf '[Daemon]\nTheme=spinner\nShowDelay=0\n' > /etc/plymouth/plymouthd.conf
fi

if [ -f /usr/share/backgrounds/dayoos-wallpaper.png ]; then
    chmod 644 /usr/share/backgrounds/dayoos-wallpaper.png || true
fi
