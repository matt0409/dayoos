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

# Live user (passwordless sudo in the live session; installer sets the real one).
id -u liveuser >/dev/null 2>&1 || useradd -m -s /bin/bash liveuser
echo "liveuser ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/liveuser
chmod 440 /etc/sudoers.d/liveuser
