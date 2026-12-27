#!/bin/bash
# Verify every package in build/packages.<suite>.list exists in the distro
# archive visible to THIS machine/container.
#
# Usage:
#   tools/check-distro-packages.sh trixie     [--update]
#   tools/check-distro-packages.sh resolute   [--update]
#
# Run it inside a container of the target distro for authoritative results:
#   docker run --rm -v "$PWD":/src -w /src debian:trixie \
#       bash tools/check-distro-packages.sh trixie --update
#   docker run --rm -v "$PWD":/src -w /src ubuntu:26.04 \
#       bash tools/check-distro-packages.sh resolute --update
#
# Exit code is non-zero if any package is missing. Meta-packages
# (dayoos-*) are built locally and skipped.
set -u
cd "$(dirname "$0")/.." || exit 2

SUITE="${1:?Usage: $0 <suite> [--update]}"
LIST="build/packages.${SUITE}.list"
[ -f "$LIST" ] || { echo "No such list: $LIST" >&2; exit 2; }

ain=${2:-}
if [ "$ain" = "--update" ]; then
    apt-get update -qq || true
fi

missing=0
checked=0
for pkg in $(grep -v '^[[:space:]#]' "$LIST" \
             | grep -v '^[[:space:]]*$' \
             | grep -v -E '^dayoos-(base|desktop|live|backup)$'); do
    checked=$((checked + 1))
    if cand=$(apt-cache policy "$pkg" 2>/dev/null | awk '/Candidate:/{print $2; exit}'); then
        if [ -n "$cand" ] && [ "$cand" != "(none)" ]; then
            printf 'OK      %-28s %s\n' "$pkg" "$cand"
        else
            printf 'MISSING %-28s (no candidate)\n' "$pkg"
            missing=$((missing + 1))
        fi
    else
        printf 'MISSING %-28s (apt-cache failed)\n' "$pkg"
        missing=$((missing + 1))
    fi
done

echo
echo "suite=$SUITE checked=$checked missing=$missing host_arch=$(dpkg --print-architecture 2>/dev/null || uname -m)"
[ "$missing" -eq 0 ]
