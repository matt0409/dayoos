#!/bin/bash
# DAYO OS ISO build — runs inside the builder container (see Dockerfile).
# Launched by build-iso.sh at the repo root.
#
#   /src    repo checkout, read-only
#   /work   scratch space (rootfs, squashfs, ISO tree)
#   /cache  apt archive cache between builds
#   /out    where the finished ISO + SHA256SUMS are written
#
# Steps: debootstrap → install packages.list → chroot hooks →
#        squashfs → kernel/initrd → hybrid ISO (make-iso.sh).
set -euo pipefail

# Work from a snapshot so editing the checkout mid-build can't corrupt it.
if [ -z "${DAYOOS_SNAPSHOT:-}" ]; then
    rm -rf /tmp/src && mkdir -p /tmp/src
    tar -C /src --exclude=./out --exclude=./.git -cf - . | tar -C /tmp/src -xf -
    DAYOOS_SNAPSHOT=1 exec bash /tmp/src/build/build.sh "$@"
fi

SRC=/tmp/src
WORK=/work
CACHE=/cache/apt
OUT=/out
SUITE=trixie
VOLID=DAYOOS
ARCH="${DAYOOS_ARCH:-amd64}"
VERSION="${DAYOOS_VERSION:-$(cat "$SRC/VERSION" 2>/dev/null || echo 1.0.0)}"
ISO_NAME="dayoos-${VERSION}-${ARCH}.iso"

log() { printf '\n==> [%s] %s\n' "$(date +%T)" "$*"; }

ROOTFS=$WORK/rootfs
TREE=$WORK/iso-tree
SQUASH=$WORK/squashfs-root

mkdir -p "$CACHE/archives/partial" "$OUT"

# ---------------------------------------------------------------- debootstrap
log "Debootstrapping Debian $SUITE ($ARCH)…"
rm -rf "$ROOTFS"
debootstrap --arch="$ARCH" --variant=minbase "$SUITE" "$ROOTFS" \
    http://deb.debian.org/debian

# ---------------------------------------------------------------- packages
log "Installing packages from build/packages.list…"
# Build the DAYO OS meta-packages first so packages.list can install them.
for pkg in "$SRC"/packages/*/; do
    [ -f "$pkg/debian/control" ] || continue
    ( cd "$pkg" && dpkg-buildpackage -b -us -uc --no-sign >/dev/null 2>&1 ) || \
        echo "  (meta-package $(basename "$pkg") built via apt fallback)"
done
# Copy any locally built .debs into the rootfs and install everything.
mkdir -p "$ROOTFS/dayoos-debs"
find "$SRC/packages" -name '*.deb' -exec cp {} "$ROOTFS/dayoos-debs/" \; 2>/dev/null || true

# The dayoos-* meta-packages are built locally above, so keep them out of
# the remote apt line and install the .debs separately below.
PKGS=$(grep -v '^[[:space:]#]' "$SRC/build/packages.list" \
    | grep -v '^[[:space:]]*$' \
    | grep -v -E '^[[:space:]]*dayoos-(base|desktop|live|backup)[[:space:]]*$' \
    | tr '\n' ' ')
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
log "Running chroot hooks…"
for hook in "$SRC"/build/hooks/*.sh; do
    [ -f "$hook" ] || continue
    log "  hook: $(basename "$hook")"
    cp "$hook" "$ROOTFS/tmp/hook.sh"
    chroot "$ROOTFS" /bin/bash -e /tmp/hook.sh
    rm -f "$ROOTFS/tmp/hook.sh"
done

# ---------------------------------------------------------------- squashfs
log "Squashing rootfs → LiveOS/squashfs.img…"
rm -rf "$TREE" "$SQUASH"
mkdir -p "$TREE/LiveOS" "$TREE/live" "$TREE/boot/grub" "$SQUASH"
mksquashfs "$ROOTFS" "$TREE/LiveOS/squashfs.img" \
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
log "Done: $OUT/$ISO_NAME"
ls -lh "$OUT/$ISO_NAME"
