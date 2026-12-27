#!/usr/bin/env python3
"""Verify a Dayo OS ISO artifact structurally (stdlib only).

Parses the ISO9660 primary volume descriptor and directory records
directly — no xorriso/isoinfo dependency — and checks the payload a
bootable Dayo ISO must contain:

  * volume label matches the expected build VOLID
  * live/filesystem.squashfs present and non-empty
  * live/vmlinuz + live/initrd.img present
  * boot/grub/grub.cfg present
  * EFI/boot/bootx64.efi (or bootaa64.efi) present (warn if absent:
    BIOS-only image)
  * optional SHA256SUMS file verification

Exit codes: 0 = all required checks pass, 1 = verification failure,
2 = usage/IO error. `--json` emits a machine-readable report.
This proves structure, not that the ISO boots — see tools/boot-test.sh
for boot smoke tests on a capable host.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SECTOR = 2048


def _le16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def _le32(data, off):
    return struct.unpack_from("<I", data, off)[0]


class IsoError(Exception):
    pass


def iso_inventory(image, with_extents=False):
    """Return (volume_label, {path: size}) walking from the PVD root."""
    pvd_at = 16 * SECTOR
    if len(image) < pvd_at + SECTOR:
        raise IsoError("file too small to contain a primary volume descriptor")
    pvd = image[pvd_at:pvd_at + SECTOR]
    if pvd[0] != 1 or pvd[1:6] != b"CD001":
        raise IsoError("no ISO9660 primary volume descriptor at sector 16")
    label = pvd[40:72].decode("ascii", errors="replace").strip()
    block_size = _le16(pvd, 128) or SECTOR
    root_record = pvd[156:156 + 34]
    root_extent = _le32(root_record, 2)
    root_len = _le32(root_record, 10)

    files = {}

    def walk(prefix, extent, length, depth):
        if depth > 6:
            return
        offset = extent * block_size
        remaining = length
        guard = 0
        while remaining > 0 and guard < 20000:
            guard += 1
            sector_left = block_size - (offset % block_size)
            if sector_left < 34:
                offset += sector_left
                remaining -= sector_left
                continue
            rec_len = image[offset]
            if rec_len == 0:
                offset += sector_left
                remaining -= sector_left
                continue
            record = image[offset:offset + rec_len]
            if len(record) < 34:
                break
            flags = record[25]
            name_len = record[32]
            raw_name = record[33:33 + name_len]
            size = _le32(record, 10)
            child_extent = _le32(record, 2)
            offset += rec_len
            remaining -= rec_len
            if raw_name in (b"\x00", b"\x01"):
                continue
            name = raw_name.decode("ascii", errors="replace") \
                .split(";")[0].rstrip(".").lower()
            # Rock Ridge: the real (long) name lives in NM
            # system-use entries; the raw 8.3 name above is
            # mangled (e.g. FILESY~1.SQU) for long names.
            su_off = 33 + name_len
            if su_off % 2:
                su_off += 1
            nm_parts = []
            while su_off + 5 <= len(record):
                sig = record[su_off:su_off + 2]
                if sig == b"\x00\x00":
                    break
                entry_len = record[su_off + 2]
                if entry_len < 5 or su_off + entry_len > len(record):
                    break
                if sig == b"NM":
                    nm_parts.append(
                        record[su_off + 5:su_off + entry_len])
                    if not (record[su_off + 4] & 0x01):
                        break
                su_off += entry_len
            if nm_parts:
                nm_name = b"".join(nm_parts).decode(
                    "ascii", errors="replace").strip()
                if nm_name and nm_name not in (".", ".."):
                    name = nm_name.lower()
                elif nm_name == ".":
                    continue
            child = f"{prefix}/{name}" if prefix else name
            if flags & 0x02:
                walk(child, child_extent, size, depth + 1)
            else:
                files[child] = (size, child_extent) if with_extents else size

    walk("", root_extent, root_len, 0)
    return label, files


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(iso_path, expected_label=None, sums_path=None):
    iso_path = Path(iso_path)
    checks = []

    def add(cid, label, ok, detail, severity="fail"):
        checks.append({"id": cid, "label": label,
                       "status": "pass" if ok else severity,
                       "detail": detail})

    try:
        image = iso_path.read_bytes()
    except OSError as exc:
        return {"iso": str(iso_path), "valid": False,
                "checks": [{"id": "read", "label": "ISO readable",
                            "status": "fail", "detail": str(exc)}]}
    add("read", "ISO readable", True, f"{len(image)} bytes")
    try:
        label, files = iso_inventory(image)
    except IsoError as exc:
        add("pvd", "ISO9660 primary volume descriptor", False, str(exc))
        return {"iso": str(iso_path), "valid": False, "checks": checks,
                "files": {}}
    add("pvd", "ISO9660 primary volume descriptor", True,
        f"volume label {label!r}")
    if expected_label:
        add("label", "Volume label matches build VOLID",
            label == expected_label,
            f"expected {expected_label!r}, found {label!r}")
    for required, cid, label_text in (
            ("live/filesystem.squashfs", "squashfs", "live/filesystem.squashfs present"),
            ("live/vmlinuz", "kernel", "live/vmlinuz present"),
            ("live/initrd.img", "initrd", "live/initrd.img present"),
            ("boot/grub/grub.cfg", "grub-cfg", "boot/grub/grub.cfg present")):
        size = files.get(required)
        add(cid, label_text, bool(size), 
            f"{size} bytes" if size else f"{required} missing/empty")
    efi = files.get("efi/boot/bootx64.efi") or files.get("efi/boot/bootaa64.efi")
    add("efi", "EFI boot binary present", bool(efi),
        f"{efi} bytes" if efi else
        "no EFI/boot/*.efi — BIOS-only image (warn)",
        severity="warn")
    add("disk-info", ".disk/info present", ".disk/info" in files,
        "present" if ".disk/info" in files else "missing", severity="warn")

    if sums_path:
        sums = Path(sums_path)
        ok = False
        detail = ""
        try:
            expected = None
            for line in sums.read_text().splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[-1].lstrip("*") == iso_path.name:
                    expected = parts[0].lower()
                    break
            if expected is None:
                detail = f"no entry for {iso_path.name} in {sums}"
            else:
                actual = sha256_of(iso_path)
                ok = actual == expected
                detail = f"sha256 {actual[:16]}… {'matches' if ok else 'MISMATCH vs ' + expected[:16]}"
        except OSError as exc:
            detail = str(exc)
        add("sha256sums", "SHA256SUMS entry verifies", ok, detail)

    valid = all(c["status"] != "fail" for c in checks)
    return {"iso": str(iso_path), "valid": valid, "checks": checks,
            "volume_label": label, "files": files}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="verify-iso.py")
    parser.add_argument("iso")
    parser.add_argument("sums", nargs="?", help="optional SHA256SUMS file")
    parser.add_argument("--expected-label")
    parser.add_argument("--extract", nargs=2, metavar=("ISO_PATH", "DEST"),
                        help="extract one file from the ISO and exit")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.extract:
        image = Path(args.iso).read_bytes()
        _label, files = iso_inventory(image, with_extents=True)
        key = args.extract[0].lower().lstrip("/")
        if key not in files:
            print(f"not found in ISO: {args.extract[0]}", file=sys.stderr)
            return 2
        size, extent = files[key]
        start = extent * SECTOR
        Path(args.extract[1]).write_bytes(image[start:start + size])
        print(f"extracted {key} ({size} bytes) -> {args.extract[1]}")
        return 0
    report = verify(args.iso, args.expected_label, args.sums)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for check in report["checks"]:
            print(f"[{check['status']}] {check['label']}: {check['detail']}")
        print("Valid:" , report["valid"])
        if report.get("files"):
            print(f"({len(report['files'])} files inventoried)")
    if not report["valid"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
