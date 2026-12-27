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
echo "OK: $ISO looks good."
