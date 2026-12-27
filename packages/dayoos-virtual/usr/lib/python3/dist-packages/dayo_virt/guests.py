"""Guest operating-system compatibility registry (§5).

Statuses are documentation-level guidance, honestly
graded. Nothing here claims a guest boots anywhere:
"Working" means the guest class is known-compatible
with QEMU/KVM defaults (x86_64, virtio-capable or
standard drivers), "Verified" is reserved and unused
until a real boot test happens on Dayo hardware.

Windows guests require a legitimate Windows license
and installation media; Dayo ships neither.
"""

STATUSES = ("Verified", "Working", "Partial",
            "Experimental", "Unsupported", "Not Tested")

GUESTS = [
    {
        "id": "dayoos", "name": "Dayo OS",
        "status": "Working",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 2048, "recommended_ram_mib": 4096,
        "recommended_vcpus": 2,
        "notes": "Same live/install media family as the "
                 "host; UEFI recommended, BIOS works.",
    },
    {
        "id": "debian", "name": "Debian (amd64)",
        "status": "Working",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 1024, "recommended_ram_mib": 2048,
        "recommended_vcpus": 2,
        "notes": "netinst/live ISOs boot directly; "
                 "virtio drivers are in-kernel.",
    },
    {
        "id": "ubuntu", "name": "Ubuntu",
        "status": "Working",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 2048, "recommended_ram_mib": 4096,
        "recommended_vcpus": 2,
        "notes": "Desktop ISOs need the recommended "
                 "resources; live media works with less.",
    },
    {
        "id": "fedora", "name": "Fedora",
        "status": "Working",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 2048, "recommended_ram_mib": 4096,
        "recommended_vcpus": 2,
        "notes": "Workstation live media boot directly.",
    },
    {
        "id": "windows", "name": "Windows (you supply media)",
        "status": "Partial",
        "machine": "q35", "firmware": "uefi",
        "min_ram_mib": 4096, "recommended_ram_mib": 8192,
        "recommended_vcpus": 4,
        "notes": "Requires your own licensed Windows "
                 "installation media and product key — "
                 "Dayo does not provide them. "
                 "Best performance needs the virtio-win "
                 "drivers from Red Hat; the default "
                 "IDE/e1000 fallback always works.",
    },
    {
        "id": "bsd", "name": "BSD systems (FreeBSD/OpenBSD)",
        "status": "Experimental",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 1024, "recommended_ram_mib": 2048,
        "recommended_vcpus": 2,
        "notes": "Installers boot under QEMU generally; "
                 "driver completeness varies by release.",
    },
    {
        "id": "other-linux", "name": "Other Linux (amd64)",
        "status": "Working",
        "machine": "q35", "firmware": "auto",
        "min_ram_mib": 1024, "recommended_ram_mib": 2048,
        "recommended_vcpus": 2,
        "notes": "Any amd64 live/install ISO should boot; "
                 "report issues with the exact ISO used.",
    },
    {
        "id": "macos", "name": "macOS",
        "status": "Unsupported",
        "machine": "q35", "firmware": "uefi",
        "min_ram_mib": 4096, "recommended_ram_mib": 8192,
        "recommended_vcpus": 4,
        "notes": "Not supported: Apple's license terms "
                 "restrict macOS guests to Apple hardware, "
                 "and required binaries are not part of "
                 "Dayo OS.",
    },
]


def list_guests():
    return {"guests": GUESTS, "statuses": list(STATUSES),
            "note": "Statuses describe QEMU/KVM "
                    "compatibility classes, not Dayo "
                    "boot tests. 'Verified' is unused "
                    "until a guest actually boots on "
                    "Dayo hardware."}


def get_guest(guest_id):
    for guest in GUESTS:
        if guest["id"] == guest_id:
            return dict(guest)
    return None
