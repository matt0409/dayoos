#!/usr/bin/env python3
"""Report the package composition of a built Dayo OS image.

Reads build/packages.<suite>.list plus the manifest written inside the
image (usr/share/dayoos/package-lists/ or packages-*.manifest.txt) and
group-inventory the result: kernel, desktop, firmware, bootloader,
installer, Dayo components, and everything else. Used to keep the ISO
lean (no unnecessary packages) and to document what ships.

Usage: report-package-composition.py PACKAGES_LIST [MANIFEST]
"""
import collections
import sys
from pathlib import Path

GROUPS = [
    ("kernel/boot", ("linux-image", "linux-headers", "systemd-boot", "grub")),
    ("firmware", ("firmware-",)),
    ("desktop (KDE Plasma/SDDM)", ("plasma-", "sddm", "konsole", "dolphin",
                                   "kwin", "breeze", "oxygen")),
    ("installer/live", ("calamares", "live-boot", "live-config", "casper",
                        "squashfs-tools")),
    ("Dayo components", ("dayoos-", "dayo-")),
    ("updates/notifications", ("unattended-upgrades", "libnotify")),
    ("network", ("network-manager", "wpasupplicant", "bluez", "modemmanager")),
]

def group_of(pkg):
    for name, prefixes in GROUPS:
        if any(pkg.startswith(p) for p in prefixes):
            return name
    return "system/base + applications"

def main(argv):
    list_path = Path(argv[1])
    pkgs = [line.strip() for line in list_path.read_text().splitlines()
            if line.strip() and not line.startswith("#")]
    counts = collections.Counter(group_of(p) for p in pkgs)
    print(f"# Dayo OS package composition — {list_path}")
    print(f"Total listed packages: {len(pkgs)}")
    for name, count in counts.most_common():
        print(f"  {name:<32} {count}")
    if len(argv) > 2:
        manifest = Path(argv[2])
        have = len(manifest.read_text().splitlines())
        print(f"Installed manifest ({manifest}): {have} packages")
    print("Largest groups are expected to be desktop + system base;")
    print("review new additions against docs/BUILD-GUIDE.md criteria.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
