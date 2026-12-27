#!/bin/bash
# Phase 13: hardware-aware performance defaults.
# Enables power-profiles-daemon when present (its "balanced" profile
# is the Dayo default). Deliberately does NOT touch vm.swappiness or
# any kernel memory setting (Phase 13 policy: recommendation only).
# NOTE: hooks run INSIDE the chroot (see build.sh) — absolute paths,
# no $ROOTFS, no nested chroot.
set -e
if [ -f /lib/systemd/system/power-profiles-daemon.service ] \
   || [ -f /usr/lib/systemd/system/power-profiles-daemon.service ]; then
    systemctl enable power-profiles-daemon >/dev/null 2>&1 || true
fi
