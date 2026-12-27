#!/bin/bash
# DAYO OS ISO build — runs inside the builder container (see Dockerfile).
# Launched by build-iso.sh at the repo root.
#
#   /src    repo checkout, read-only
#   /work   scratch space (rootfs, squashfs, ISO tree)
#   /cache  apt archive cache between builds
#   /out    where the finished ISO + SHA256SUMS are written
#
# Steps: debootstrap → install packages.<suite>.list → chroot hooks →
#        squashfs → kernel/initrd → hybrid ISO (make-iso.sh).
set -euo pipefail

# Work from a snapshot so editing the checkout mid-build can't corrupt it.
if [ -z "${DAYOOS_SNAPSHOT:-}" ]; then
    rm -rf /tmp/src && mkdir -p /tmp/src
    tar -C /src --exclude=./out --exclude=./.git -cf - . | tar -C /tmp/src -xf -
    DAYOOS_SNAPSHOT=1 exec bash /tmp/src/build/build.sh "$@"
fi

SRC=/tmp/src
# Centralized release identity (build/build.conf); env vars win.
if [ -f "$SRC/build/build.conf" ]; then
    # shellcheck disable=SC1091
    . "$SRC/build/build.conf"
fi
WORK=/work
CACHE=/cache/apt
OUT=/out
# Dual-base build (Phase 7 spike): default stays Debian/trixie until the
# Ubuntu-based ISO passes the VM boot gate; select with DAYOOS_DISTRO
# (exported by build-iso.sh DISTRO=ubuntu) or DAYOOS_SUITE/MIRROR directly.
DISTRO="${DAYOOS_DISTRO:-debian}"
case "$DISTRO" in
    debian)
        SUITE="${DAYOOS_SUITE:-trixie}"
        MIRROR="${DAYOOS_MIRROR:-http://deb.debian.org/debian}"
        COMPONENTS="${DAYOOS_COMPONENTS:-main contrib nonfree nonfree-firmware}"
        ;;
    ubuntu)
        SUITE="${DAYOOS_SUITE:-resolute}"
        MIRROR="${DAYOOS_MIRROR:-http://archive.ubuntu.com/ubuntu}"
        COMPONENTS="${DAYOOS_COMPONENTS:-main restricted universe multiverse}"
        ;;
    *) echo "Unsupported DISTRO: $DISTRO (use debian or ubuntu)" >&2; exit 1 ;;
esac
PACKAGES_LIST="$SRC/build/packages.${SUITE}.list"
[ -f "$PACKAGES_LIST" ] || PACKAGES_LIST="$SRC/build/packages.list"
VOLID="${DAYOOS_VOLID:-DAYOOS}"
CHANNEL="${DAYOOS_CHANNEL:-development}"
if [ -n "${DAYOOS_BUILD_ID:-}" ]; then
    BUILD_ID="$DAYOOS_BUILD_ID"
elif [ -n "${DAYO_GIT_SHA:-}" ]; then
    BUILD_ID=$(printf '%s' "$DAYO_GIT_SHA" | cut -c1-12)
else
    BUILD_ID="$(date -u +%Y%m%d)"
fi
ARCH="${DAYOOS_ARCH:-amd64}"
VERSION="${DAYOOS_VERSION:-$(cat "$SRC/VERSION" 2>/dev/null || echo 1.0.0)}"
ISO_NAME="dayoos-${VERSION}-${ARCH}.iso"

log() { printf '\n==> [%s] %s\n' "$(date +%T)" "$*"; }

ROOTFS=$WORK/rootfs
TREE=$WORK/iso-tree
SQUASH=$WORK/squashfs-root

mkdir -p "$CACHE/archives/partial" "$OUT"

# ---------------------------------------------------------------- debootstrap
log "Debootstrapping $DISTRO $SUITE ($ARCH) from $MIRROR…"
rm -rf "$ROOTFS"
debootstrap --arch="$ARCH" --variant=minbase \
    --components="$COMPONENTS" "$SUITE" "$ROOTFS" "$MIRROR"

# ---------------------------------------------------------------- packages
log "Installing packages from $PACKAGES_LIST…"
# Build the DAYO OS meta-packages first so the package list can install them.
# (Snapshot copies only: per-distro Depends adjustments never touch the repo.)
for pkg in "$SRC"/packages/*/; do
    [ -f "$pkg/debian/control" ] || continue
    ( cd "$pkg" \
      && if [ "$DISTRO" = ubuntu ]; then \
             sed -i 's/linux-image-amd64/linux-image-generic/g' debian/control; \
         fi \
      && dpkg-buildpackage -b -us -uc --no-sign >/dev/null 2>&1 ) || \
        echo "  (meta-package $(basename "$pkg") built via apt fallback)"
done
# Copy any locally built .debs into the rootfs and install everything.
mkdir -p "$ROOTFS/dayoos-debs"
find "$SRC/packages" -name '*.deb' -exec cp {} "$ROOTFS/dayoos-debs/" \; 2>/dev/null || true
# Fail loudly instead of shipping an ISO silently missing a Dayo
# component whose .deb failed to build above.
for _p in $(grep -v '^[[:space:]#]' "$PACKAGES_LIST" \
              | grep -E '^[[:space:]]*dayoos-' \
              | tr -d ' \r'); do
    ls "$ROOTFS/dayoos-debs/${_p}_"*.deb >/dev/null 2>&1 || {
        echo "ERROR: Dayo meta-package $_p did not build (.deb missing) — aborting rather than shipping an incomplete ISO." >&2
        exit 1
    }
done

# The dayoos-* meta-packages are built locally above, so keep them out of
# the remote apt line and install the .debs separately below.
PKGS=$(grep -v '^[[:space:]#]' "$PACKAGES_LIST" \
    | grep -v '^[[:space:]]*$' \
    | grep -v -E '^[[:space:]]*dayoos-(base|desktop|live|backup|compat|appcenter|devices|installer|updates|performance|security|ai|gaming|maintenance|sdk|cloud|smarthome|accessibility|localization|network|files|diagnostics|studio|virtual)[[:space:]]*$' \
    | tr '\n' ' ')
# Ubuntu kernel meta-package name differs (also on amd64).
if [ "$DISTRO" = ubuntu ]; then
    PKGS=$(echo "$PKGS" | sed -e 's/linux-image-amd64/linux-image-generic/')
fi
# On arm64 the amd64-only package names don't exist; swap kernel/boot names.
if [ "$ARCH" = arm64 ]; then
    PKGS=$(echo "$PKGS" | sed -e 's/linux-image-amd64/linux-image-arm64/' \
        -e 's/grub-efi-amd64/grub-efi-arm64/' \
        -e 's/grub-efi-amd64-signed/grub-efi-arm64-signed/' \
        -e 's/amd64-microcode//g' -e 's/intel-microcode//g' \
        -e 's/firmware-amd-graphics//g' -e 's/firmware-intel-graphics//g' \
        -e 's/firmware-intel-misc//g' -e 's/firmware-iwlwifi//g' \
        -e 's/firmware-nvidia-graphics//g' -e 's/firmware-sof-signed//g')
fi

chroot "$ROOTFS" /bin/bash -eux <<EOF
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends --no-install-suggests $PKGS
if ls /dayoos-debs/*.deb >/dev/null 2>&1; then
    apt-get install -y --no-install-recommends /dayoos-debs/*.deb
fi
rm -rf /dayoos-debs
EOF

# Save the signed-EFI packages for the ISO pool BEFORE the cleanup hook
# empties the apt cache. make-iso.sh extracts shim/GRUB from these.
log "Saving Secure Boot packages for the ISO pool…"
mkdir -p "$WORK/efi-debs"
for p in shim-signed grub-efi-amd64-signed grub-efi-arm64-signed \
         shim-helpers-amd64-signed shim-helpers-arm64-signed; do
    cp "$ROOTFS"/var/cache/apt/archives/${p}_*.deb "$WORK/efi-debs/" 2>/dev/null || true
done
ls -lh "$WORK/efi-debs/" || true

# ---------------------------------------------------------------- hooks
# Release meta for in-chroot hooks (hooks cannot see $SRC inside the
# chroot; hook 99-release-branding reads these, then removes them).
mkdir -p "$ROOTFS/tmp/dayo-meta"
cp "$SRC/VERSION" "$ROOTFS/tmp/dayo-meta/VERSION" 2>/dev/null || true
cp "$SRC/build/build.conf" "$ROOTFS/tmp/dayo-meta/build.conf" 2>/dev/null || true
log "Running chroot hooks…"
for hook in "$SRC"/build/hooks/*.sh; do
    [ -f "$hook" ] || continue
    log "  hook: $(basename "$hook")"
    cp "$hook" "$ROOTFS/tmp/hook.sh"
    chroot "$ROOTFS" /bin/bash -e /tmp/hook.sh
    rm -f "$ROOTFS/tmp/hook.sh"
done

# Ship the per-suite package lists so the installed App Center can label
# "Verified — included in the Dayo OS image" from on-system data.
mkdir -p "$ROOTFS/usr/share/dayoos/package-lists"
cp "$SRC"/build/packages.*.list "$ROOTFS/usr/share/dayoos/package-lists/" 2>/dev/null || true

# Desktop wallpaper ships if branding art is present (original Dayo art).
if [ -f "$SRC/branding/wallpaper.png" ]; then
    mkdir -p "$ROOTFS/usr/share/backgrounds"
    cp "$SRC/branding/wallpaper.png" "$ROOTFS/usr/share/backgrounds/dayoos-wallpaper.png"
fi

# ---------------------------------------------------------------- squashfs
log "Squashing rootfs → live/filesystem.squashfs…"
rm -rf "$TREE" "$SQUASH"
mkdir -p "$TREE/live" "$TREE/boot/grub" "$SQUASH"
mksquashfs "$ROOTFS" "$TREE/live/filesystem.squashfs" \
    -comp zstd -Xcompression-level 19 -b 1M -noappend -quiet

# Kernel + initrd from the installed system.
KVER=$(ls "$ROOTFS/lib/modules" | head -n1)
cp "$ROOTFS/boot/vmlinuz-$KVER" "$TREE/live/vmlinuz"
cp "$ROOTFS/boot/initrd.img-$KVER" "$TREE/live/initrd.img"
echo "$KVER" > "$TREE/live/kernel.version"

# GRUB config + theme.
cp "$SRC/build/iso/grub.cfg" "$TREE/boot/grub/grub.cfg"
sed -i "s/@VOLID@/$VOLID/g; s/@VERSION@/$VERSION/g" "$TREE/boot/grub/grub.cfg"
mkdir -p "$TREE/boot/grub/themes/dayoos"
cp "$SRC"/branding/grub-theme/* "$TREE/boot/grub/themes/dayoos/" 2>/dev/null || true

# Pool of signed EFI packages that make-iso.sh needs for Secure Boot.
mkdir -p "$TREE/pool/efi"
cp "$WORK"/efi-debs/*.deb "$TREE/pool/efi/" 2>/dev/null || true

# ---------------------------------------------------------------- ISO
log "Writing hybrid ISO → $OUT/$ISO_NAME…"
bash "$SRC/build/iso/make-iso.sh" "$TREE" "$OUT/$ISO_NAME" "$VOLID"

# Checksums.
( cd "$OUT" && sha256sum "$ISO_NAME" > SHA256SUMS )

# Release manifest (build metadata + artifact identity). A checksum
# proves integrity of the download, not trust of the source — see
# docs/RELEASE-POLICY.md.
ISO_SHA256=$(sha256sum "$OUT/$ISO_NAME" | awk '{print $1}')
ISO_SIZE=$(stat -c%s "$OUT/$ISO_NAME")
PKG_COUNT=0
if [ -f "$ROOTFS/usr/share/dayoos/manifest.txt" ]; then
    PKG_COUNT=$(wc -l < "$ROOTFS/usr/share/dayoos/manifest.txt")
fi
python3 - "$OUT/release-manifest.json" <<PYEOF
import json, sys
manifest = {
    "product": "${DAYOOS_NAME:-Dayo OS}",
    "version": "$VERSION",
    "build_id": "$BUILD_ID",
    "channel": "$CHANNEL",
    "codename": "${DAYOOS_CODENAME:-Aurora}",
    "architecture": "$ARCH",
    "distro": "$DISTRO",
    "suite": "$SUITE",
    "kernel": "$KVER",
    "volume_id": "$VOLID",
    "iso_file": "$ISO_NAME",
    "iso_size_bytes": $ISO_SIZE,
    "iso_sha256": "$ISO_SHA256",
    "installed_package_count": $PKG_COUNT,
    "git_commit": "${DAYO_GIT_SHA:-unknown}",
    "built_at_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "boot_modes": ["uefi-signed-shim", "bios-eltorito (amd64)"],
}
open(sys.argv[1], "w").write(json.dumps(manifest, indent=2) + "\n")
PYEOF
cp "$ROOTFS/usr/share/dayoos/manifest.txt" "$OUT/packages-$ARCH-$SUITE.manifest.txt" 2>/dev/null || true

# Structural verification of the artifact we just built. A build whose
# ISO does not parse back is a failed build.
if [ -f "$SRC/tools/verify-iso.py" ]; then
    log "Verifying ISO structure…"
    python3 "$SRC/tools/verify-iso.py" --expected-label "$VOLID" \
        "$OUT/$ISO_NAME" "$OUT/SHA256SUMS"
fi
log "Done: $OUT/$ISO_NAME"
ls -lh "$OUT/$ISO_NAME"
