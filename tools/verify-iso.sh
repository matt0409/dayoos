#!/bin/bash
# Verify a DAYO OS ISO against its SHA256SUMS, and sanity-check the image.
# Usage: ./tools/verify-iso.sh out/dayoos-1.0.0-amd64.iso
set -euo pipefail

ISO="${1:?Usage: $0 <iso-file>}"
[ -f "$ISO" ] || { echo "Not found: $ISO" >&2; exit 1; }
DIR=$(dirname "$ISO")
SUMS="$DIR/SHA256SUMS"

if [ -f "$SUMS" ]; then
    echo "==> Checking checksum…"
    ( cd "$DIR" && sha256sum -c SHA256SUMS )
else
    echo "==> No SHA256SUMS next to the ISO — computing hash:"
    sha256sum "$ISO"
fi

echo "==> ISO info:"
file "$ISO"
ls -lh "$ISO"

if command -v xorriso >/dev/null 2>&1; then
    echo "==> Boot catalog:"
    xorriso -indev "$ISO" -report_el_torito as_mkisofs 2>/dev/null | head -20 || true
fi
echo "==> Backup & Recovery payload (dayo-backup / recovery console):"
if command -v xorriso >/dev/null 2>&1 && command -v unsquashfs >/dev/null 2>&1; then
    _vtmp=$(mktemp -d)
    if xorriso -osirrox on -indev "$ISO" -extract /live/filesystem.squashfs "$_vtmp/squashfs.img" >/dev/null 2>&1 \
        && [ -f "$_vtmp/squashfs.img" ]; then
        if unsquashfs -l "$_vtmp/squashfs.img" 2>/dev/null \
            | grep -E "dayo-backup$|dayo_backup/engine.py|dayo-recovery$" >/dev/null; then
            echo "  present in squashfs.img"
        else
            echo "  WARNING: Dayo Backup payload NOT found in squashfs.img"
        fi
    else
        echo "  skipped (could not extract live/filesystem.squashfs)"
    fi
    rm -rf "$_vtmp"
else
    echo "  skipped (xorriso/unsquashfs not installed)"
fi
echo "OK: $ISO looks good."
