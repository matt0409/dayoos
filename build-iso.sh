#!/bin/bash
# DAYO OS ISO builder — builds a bootable live/install ISO into ./out
# using the builder container (build/Dockerfile).
#
# Usage:
#   ./build-iso.sh            # build for your host architecture (amd64/arm64)
#   ARCH=arm64 ./build-iso.sh # cross-build for ARM64
#   ARCH=amd64 ./build-iso.sh # explicit x86_64
#
# Requires Docker. The ISO lands in ./out/dayoos-<version>-<arch>.iso
# along with SHA256SUMS.
set -euo pipefail
cd "$(dirname "$0")"

ARCH="${ARCH:-$(uname -m | sed -e 's/x86_64/amd64/' -e 's/aarch64/arm64/')}"
case "$ARCH" in
    amd64|x86_64) ARCH=amd64; PLATFORM=linux/amd64 ;;
    arm64|aarch64) ARCH=arm64; PLATFORM=linux/arm64 ;;
    *) echo "Unsupported architecture: $ARCH (use amd64 or arm64)" >&2; exit 1 ;;
esac

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is required but not found. Install it from https://www.docker.com/" >&2
    exit 1
fi

echo "==> Building DAYO OS ISO for $ARCH (platform $PLATFORM)"
docker build --platform "$PLATFORM" -t "dayoos-builder:$ARCH" build
mkdir -p out

docker run --rm \
    --platform "$PLATFORM" \
    --cap-add SYS_ADMIN \
    --security-opt apparmor=unconfined \
    -e DAYOOS_ARCH="$ARCH" \
    -v "$PWD":/src:ro \
    -v "$PWD/out":/out \
    -v "dayoos-work-$ARCH":/work \
    -v "dayoos-cache-$ARCH":/cache \
    "dayoos-builder:$ARCH" bash /src/build/build.sh

echo
echo "==> Done. ISO(s) in ./out/:"
ls -lh out/*.iso 2>/dev/null || ls -lh out/
