#!/bin/bash
# Writes the bootable hybrid ISO from an assembled tree.
#
#   make-iso.sh <tree> <output.iso> <volume label>
#
# UEFI boots through Debian's signed shim + GRUB (Secure Boot compatible).
# On amd64 legacy BIOS also boots via GRUB's El Torito image. The ISO is
# hybrid, so it works from CD, DVD, or USB stick (dd / Rufus / Ventoy).
#
# The tree must contain pool/efi/ with the signed shim/GRUB packages
# (build.sh saves them there from the apt cache before cleanup runs).
set -euo pipefail

tree=$1
out=$2
volid=$3

arch=${DAYOOS_ARCH:-}
if [ -z "$arch" ]; then
    case "$(uname -m)" in
        x86_64)  arch=amd64 ;;
        aarch64) arch=arm64 ;;
        *)       arch=amd64 ;;
    esac
fi

# Firmware fallback names differ per architecture.
if [ "$arch" = arm64 ]; then
    bootfile=bootaa64.efi
    grubfile=grubaa64.efi
else
    bootfile=bootx64.efi
    grubfile=grubx64.efi
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/debs"

# --- Extract the signed EFI binaries from the saved .deb pool ---
for pkg in shim-signed grub-efi-amd64-signed grub-efi-arm64-signed \
           shim-helpers-amd64-signed shim-helpers-arm64-signed; do
    for deb in "$tree"/pool/efi/${pkg}_*.deb "$tree"/pool/main/${pkg}_*.deb; do
        if [ -f "$deb" ]; then
            dpkg-deb -x "$deb" "$work/debs"
        fi
    done
done

shim=$(find "$work/debs" -name 'shim*.efi.signed' -print | sort | head -n1)
mok=$(find "$work/debs" -name 'mm*.efi.signed' -print | sort | head -n1)
grubefi=$(find "$work/debs" -name 'gcd*.efi.signed' -print | sort | head -n1)

if [ -z "$shim" ] || [ -z "$grubefi" ]; then
    echo "ERROR: signed EFI binaries not found in $tree/pool/efi/." >&2
    echo "make-iso.sh needs shim-signed and grub-efi-<arch>-signed packages." >&2
    exit 1
fi

mkdir -p "$tree/.disk"
echo "DAYO OS live" > "$tree/.disk/info"

# --- EFI system partition image (what UEFI firmware boots from) ---
efi_dir=$tree/boot/grub
mkdir -p "$efi_dir"
efi_img=$efi_dir/efi.img
rm -f "$efi_img"
# Shim + GRUB + key manager come to about 5 MB; allocate 16 MB.
mkfs.msdos -C "$efi_img" 16384 >/dev/null
mmd -i "$efi_img" ::/EFI ::/EFI/boot
mcopy -i "$efi_img" "$shim" "::/EFI/boot/$bootfile"
mcopy -i "$efi_img" "$grubefi" "::/EFI/boot/$grubfile"
if [ -n "$mok" ]; then
    mcopy -i "$efi_img" "$mok" ::/EFI/boot/mmx64.efi
fi

# Same files as plain ISO files, so Rufus-style file copies still boot.
mkdir -p "$tree/EFI/boot"
cp "$shim" "$tree/EFI/boot/$bootfile"
cp "$grubefi" "$tree/EFI/boot/$grubfile"
if [ -n "$mok" ]; then
    cp "$mok" "$tree/EFI/boot/mmx64.efi"
fi

# --- Legacy BIOS (amd64 only): El Torito GRUB core ---
bios=0
if [ "$arch" = amd64 ]; then
    mkdir -p "$tree/boot/grub/i386-pc" "$tree/boot/grub/fonts"
    cp /usr/lib/grub/i386-pc/*.mod /usr/lib/grub/i386-pc/*.lst \
        "$tree/boot/grub/i386-pc/" 2>/dev/null || true
    cp /usr/share/grub/unicode.pf2 "$tree/boot/grub/fonts/" 2>/dev/null || true
    if grub-mkimage -O i386-pc-eltorito -p /boot/grub \
            -o "$tree/boot/grub/i386-pc/eltorito.img" \
            biosdisk iso9660 normal search search_label configfile \
            gfxterm gfxmenu all_video png font echo test halt 2>/dev/null; then
        bios=1
    fi
fi

# --- Checksums of the payload (verification / reset-copy) ---
(
    cd "$tree"
    find live/filesystem.squashfs live/vmlinuz live/initrd.img .disk/info pool \
        -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum \
        > live/reset.sha256
)

# --- Write the hybrid ISO ---
args=(-as mkisofs -volid "$volid" -V "$volid" -J -joliet-long -r
      -isohybrid-gpt-basdat -o "$out")
if [ "$bios" = 1 ]; then
    args+=(-isohybrid-mbr /usr/lib/ISOLINUX/isohdpfx.bin
           -b boot/grub/i386-pc/eltorito.img -no-emul-boot)
fi
args+=(-eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot)
xorriso "${args[@]}" "$tree"

echo "ISO written: $out"
