#!/bin/bash
# Dayo Backup & Recovery: enable the scheduler timer and the (kernel-flag
# gated) recovery service, and create system state/config directories.
# Runs in the live rootfs chroot during the ISO build.
set -euo pipefail

mkdir -p /etc/dayoos /var/lib/dayoos-backup
chmod 700 /var/lib/dayoos-backup

# Byte-compile the engine so first runs are fast and syntax errors surface
# at build time rather than on a user's machine.
if command -v python3 >/dev/null 2>&1; then
    python3 -m compileall -q /usr/lib/python3/dist-packages/dayo_backup || true
fi

# Offline `systemctl enable` works inside the chroot (it only creates
# symlinks). The recovery service additionally requires
# dayoos.mode=recovery on the kernel command line, so enabling it here has
# no effect on normal boots.
if command -v systemctl >/dev/null 2>&1; then
    systemctl enable dayo-backup.timer >/dev/null 2>&1 || true
    systemctl enable dayo-recovery.service >/dev/null 2>&1 || true
fi
