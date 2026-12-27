#!/bin/bash
# DAYO OS ISO builder — builds a bootable live/install ISO into ./out
# using the builder container (build/Dockerfile).
#
# Usage:
#   ./build-iso.sh            # build for your host architecture (amd64/arm64)
#   ARCH=arm64 ./build-iso.sh # cross-build for ARM64
#   ARCH=amd64 ./build-iso.sh # explicit x86_64
#   DISTRO=ubuntu ./build-iso.sh # Ubuntu 26.04 LTS base (migration spike;
#                                # default remains debian/trixie until the
#                                # Phase 7 VM gate passes - see
#                                # docs/DAYO-OS-ARCHITECTURE-PLAN.md)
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

DISTRO="${DISTRO:-debian}"
case "$DISTRO" in
    debian) BASE_IMAGE=debian:trixie ;;
    ubuntu) BASE_IMAGE=ubuntu:26.04 ;;
    *) echo "Unsupported DISTRO: $DISTRO (use debian or ubuntu)" >&2; exit 1 ;;
esac

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is required but not found. Install it from https://www.docker.com/" >&2
    exit 1
fi

echo "==> Building DAYO OS ISO for $ARCH (platform $PLATFORM, distro $DISTRO, base $BASE_IMAGE)"
docker build --platform "$PLATFORM" --build-arg BASE_IMAGE="$BASE_IMAGE" -t "dayoos-builder:$ARCH-$DISTRO" build
mkdir -p out

GIT_SHA="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
mkdir -p out
docker run --rm \
    --platform "$PLATFORM" \
    --cap-add SYS_ADMIN \
    --security-opt apparmor=unconfined \
    -e DAYOOS_ARCH="$ARCH" \
    -e DAYOOS_DISTRO="$DISTRO" \
    -e DAYO_GIT_SHA="$GIT_SHA" \
    -v "$PWD":/src:ro \
    -v "$PWD/out":/out \
    -v "dayoos-work-$ARCH":/work \
    -v "dayoos-cache-$ARCH":/cache \
    "dayoos-builder:$ARCH-$DISTRO" bash /src/build/build.sh 2>&1 | tee "out/build-$ARCH-$DISTRO.log"

echo
echo "==> Done. ISO(s) in ./out/:"
ls -lh out/*.iso 2>/dev/null || ls -lh out/
