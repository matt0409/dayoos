#!/bin/bash
# Dayo OS build prerequisite checker. Read-only: reports what the
# selected build mode needs and whether it is present. Exit 1 when a
# required item is missing, 0 when everything required is present.
#
#   tools/check-build-prereqs.sh            # docker mode (default)
#   tools/check-build-prereqs.sh --native   # native tools mode
set -u

mode=docker
if [ "${1:-}" = "--native" ]; then mode=native; fi

missing=0
check_cmd() {
    if command -v "$1" >/dev/null 2>&1; then
        echo "  ok      $1 ($(command -v "$1"))"
    else
        echo "  MISSING $1"
        missing=1
    fi
}

echo "DAYO OS build prerequisites (mode: $mode)"
if [ "$mode" = docker ]; then
    check_cmd docker
    echo "  note    build-iso.sh also needs: git (for build id), ~20 GB free disk"
else
    for tool in debootstrap mksquashfs xorriso grub-mkimage dpkg-deb dpkg-buildpackage \
                mkfs.msdos mmd mcopy python3 sha256sum tar; do
        check_cmd "$tool"
    done
    echo "  note    native mode also needs root/chroot capability (run in a VM or container)"
fi

# Free disk space in the repo (build needs room for rootfs + ISO + cache)
avail_kb=$(df -Pk . 2>/dev/null | awk 'NR==2 {print $4}')
if [ -n "${avail_kb:-}" ]; then
    if [ "$avail_kb" -ge 20971520 ]; then
        echo "  ok      disk space (${avail_kb} KiB available >= 20 GiB)"
    else
        echo "  warn    disk space (${avail_kb} KiB available; 20 GiB+ recommended)"
    fi
fi

if [ "$missing" -ne 0 ]; then
    echo "RESULT: MISSING prerequisites — build cannot proceed in $mode mode."
    exit 1
fi
echo "RESULT: prerequisites satisfied for $mode mode."
