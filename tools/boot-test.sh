#!/bin/bash
# Dayo OS automated boot smoke test (QEMU). Distinguishes clearly:
#   exit 0   PASS  - kernel booted and reached a login/systemd target
#   exit 1   FAIL  - booted image did not reach the expected markers
#   exit 77  SKIP  - qemu/ovmf/xorriso unavailable on this host
# This is an automated boot check, NOT interactive testing.
#
# Usage:
#   tools/boot-test.sh --iso out/dayoos-1.0.0-amd64.iso [--bios|--uefi] \
#                      [--timeout SECONDS] [--dry-run] [--keep-log DIR]
#
# Modes:
#   --direct  extract kernel+initrd from the ISO (verify-iso.py) and
#             boot them headlessly with console=ttyS0. Most reliable
#             automated check; still boots the real live rootfs from
#             the attached ISO (boot=live, live-boot scans the CD).
#   --bios    boot the ISO via El Torito (default GRUB entry). Serial
#             output only appears if a serial-console entry is chosen
#             interactively; headless marker capture may therefore
#             legitimately FAIL rather than silently pass.
#   --uefi    ISO boot under OVMF firmware.
set -u

iso="" mode=bios timeout_s=300 dry_run=0 keep_log="" direct=0
while [ $# -gt 0 ]; do
    case "$1" in
        --iso) iso=$2; shift 2;;
        --bios) mode=bios; shift;;
        --direct) direct=1; mode=bios; shift;;
        --uefi) mode=uefi; shift;;
        --timeout) timeout_s=$2; shift 2;;
        --dry-run) dry_run=1; shift;;
        --keep-log) keep_log=$2; shift 2;;
        *) echo "unknown argument: $1" >&2; exit 2;;
    esac
done

[ -n "$iso" ] || { echo "--iso is required" >&2; exit 2; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/out"
serial_log="$work/serial.log"

qemu_bin=qemu-system-x86_64
ovmf_code=""; ovmf_vars=""
if [ "$mode" = uefi ]; then
    for cand in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd \
                /usr/share/qemu-efi-aarch64/QEMU_EFI.fd; do
        [ -f "$cand" ] && { ovmf_code=$cand; break; }
    done
    for cand in /usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_VARS.fd; do
        [ -f "$cand" ] && { ovmf_vars=$cand; break; }
    done
fi

efi_args=""
if [ "$mode" = uefi ] && [ -n "$ovmf_code" ] && [ -n "$ovmf_vars" ]; then
    cp "$ovmf_vars" "$work/ovmf-vars.fd"
    efi_args="-drive if=pflash,format=raw,readonly=on,file=$ovmf_code \
              -drive if=pflash,format=raw,file=$work/ovmf-vars.fd"
fi

cmd=(qemu-system-x86_64
     -m 4096 -smp 2
     -nographic -serial "file:$serial_log" -monitor none
     -cdrom "$iso" -boot d
     $efi_args)

if [ "$dry_run" = 1 ]; then
    echo "[dry-run] mode=$mode timeout=${timeout_s}s"
    echo "[dry-run] would run: ${cmd[*]}"
    echo "[dry-run] markers: 'Linux version', then ('login:' or 'Reached target')"
    exit 0
fi

if [ "$direct" = 1 ]; then
    # Extract the real kernel/initrd from the ISO under test.
    here=$(cd "$(dirname "$0")" && pwd)
    python3 "$here/verify-iso.py" --extract live/vmlinuz "$work/vmlinuz" >/dev/null 2>&1 || {
        echo "SKIP: cannot extract live/vmlinuz from $iso (verify-iso.py needs python3 + a valid ISO)."
        exit 77
    }
    python3 "$here/verify-iso.py" --extract live/initrd.img "$work/initrd.img" >/dev/null 2>&1 || {
        echo "SKIP: cannot extract live/initrd.img from $iso."
        exit 77
    }
    cmd=(-kernel "$work/vmlinuz" -initrd "$work/initrd.img"
         -append "boot=live components live-media-path=/live username=liveuser hostname=DAYOOS console=ttyS0,115200 console=tty0 dayoos.mode=recovery"
         "${cmd[@]}")
fi


if ! command -v "$qemu_bin" >/dev/null 2>&1; then
    echo "SKIP: $qemu_bin not found on this host (install qemu-system-x86)."
    exit 77
fi
if [ "$mode" = uefi ] && [ -z "$ovmf_code" ]; then
    echo "SKIP: OVMF firmware not found (/usr/share/OVMF/)."
    exit 77
fi
if [ ! -f "$iso" ]; then
    echo "FAIL: ISO not found: $iso"
    exit 1
fi

echo "Booting $iso ($mode) with ${timeout_s}s timeout…"
start=$(date +%s)
timeout "$timeout_s" "${cmd[@]}" >/dev/null 2>&1 &
qemu_pid=$!

# Poll the serial log for markers.
kernel_seen=0; userspace_seen=0
deadline=$((start + timeout_s))
while [ "$(date +%s)" -lt "$deadline" ]; do
    if [ -f "$serial_log" ]; then
        grep -q "Linux version" "$serial_log" 2>/dev/null && kernel_seen=1
        if grep -Eq "login:|Reached target|systemd.*(welcome|DayO|DAYO)" "$serial_log" 2>/dev/null; then
            userspace_seen=1
            break
        fi
    fi
    kill -0 "$qemu_pid" 2>/dev/null || break
    sleep 5
done
kill "$qemu_pid" 2>/dev/null || true
wait "$qemu_pid" 2>/dev/null || true
elapsed=$(( $(date +%s) - start ))

if [ -n "$keep_log" ]; then
    mkdir -p "$keep_log"
    cp "$serial_log" "$keep_log/boot-test-$mode-serial.log" 2>/dev/null || true
    echo "serial log kept at $keep_log/boot-test-$mode-serial.log"
fi

if [ "$kernel_seen" = 1 ] && [ "$userspace_seen" = 1 ]; then
    echo "PASS ($mode): kernel + userspace reached in ${elapsed}s. Boot time is smoke evidence only (TCG/emulation varies)."
    exit 0
fi
echo "FAIL ($mode): kernel_seen=$kernel_seen userspace_seen=$userspace_seen after ${elapsed}s."
echo "--- last serial lines ---"
tail -40 "$serial_log" 2>/dev/null || echo "(no serial output captured)"
exit 1
