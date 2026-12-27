#!/bin/bash
# Phase 13: hardware-aware performance defaults.
# Enables power-profiles-daemon when present (its "balanced" profile
# is the Dayo default). Deliberately does NOT touch vm.swappiness or
# any kernel memory setting (Phase 13 policy: recommendation only).
set -e
if [ -f "$ROOTFS/lib/systemd/system/power-profiles-daemon.service" ] \
   || [ -f "$ROOTFS/usr/lib/systemd/system/power-profiles-daemon.service" ]; then
    chroot "$ROOTFS" systemctl enable power-profiles-daemon >/dev/null 2>&1 || true
fi
