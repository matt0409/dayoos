#!/bin/bash
# Locale, timezone, and hostname for the live system.
set -euo pipefail

echo "en_US.UTF-8 UTF-8" >> /etc/locale.gen
echo "fil_PH.UTF-8 UTF-8" >> /etc/locale.gen
locale-gen

echo "DAYOOS" > /etc/hostname
echo "127.0.1.1 DAYOOS" >> /etc/hosts

ln -sf /usr/share/zoneinfo/Asia/Manila /etc/localtime
echo "Asia/Manila" > /etc/timezone

# The live user is intentionally NOT baked into the squashfs. Debian
# live-config creates it at boot (kernel cmdline: username=liveuser;
# 0030-user-setup + 0040-sudo + 0085-sddm components) inside the live
# overlay only, so an installed target unpacked from this rootfs can
# never inherit a passwordless live account. Calamares still runs the
# remove-liveuser safeguard for any legacy baked-in account.
