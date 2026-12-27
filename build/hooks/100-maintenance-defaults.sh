#!/bin/bash
# Phase 19: maintenance defaults in the image. Runs INSIDE the
# chroot. Installs the Dayo GRUB recovery-entries snippet from
# the dayoos-maintenance package into /etc/grub.d so the next
# update-grub (normal system maintenance) gains recovery and
# safe-graphics entries. The shipped systemd timer templates
# and polkit policy arrive with the package itself; scheduler
# presets stay OFF until the user enables them.
set -e
SRC=/usr/share/dayoos/maintenance/grub.d/41-dayo-recovery
if [ -f "$SRC" ]; then
    mkdir -p /etc/grub.d
    install -m 0755 "$SRC" /etc/grub.d/41-dayo-recovery
fi
exit 0
