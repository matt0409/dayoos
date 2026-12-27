"""Dayo application permission model (Phase 20, SDK §9).

Applications declare permissions in dayo.json. The SDK
validates them (least-privilege lint), maps the mappable
ones to Flatpak sandbox arguments, and refuses privilege
escalation requests outright. Enforcement on the target
system is Flatpak's sandbox (bubblewrap) plus Polkit for
privileged operations — the SDK never grants root.

Declared-only in SDK 1.0 (validator warns, installs are
reviewed): camera, microphone, bluetooth, location,
background. No Flatpak flags are invented for them.
"""

# permission -> (flatpak args, description)
PERMISSIONS = {
    "network": (
        ["--share=network"],
        "Access the network (equivalent to Flatpak "
        "--share=network)"),
    "notifications": (
        ["--talk-name=org.freedesktop.Notifications"],
        "Post desktop notifications"),
    "filesystem:home": (
        ["--filesystem=home"],
        "Read/write the user's home directory"),
    "filesystem:home:ro": (
        ["--filesystem=home:ro"],
        "Read-only access to the home directory"),
    "filesystem:xdg-documents": (
        ["--filesystem=xdg-documents"],
        "Access ~/Documents"),
    "filesystem:xdg-download": (
        ["--filesystem=xdg-download"],
        "Access ~/Downloads"),
    "filesystem:xdg-pictures": (
        ["--filesystem=xdg-pictures"], "Access ~/Pictures"),
    "filesystem:xdg-music": (
        ["--filesystem=xdg-music"], "Access ~/Music"),
    "filesystem:xdg-videos": (
        ["--filesystem=xdg-videos"], "Access ~/Videos"),
    "gpu": (
        ["--device=dri"],
        "GPU rendering (dri device)"),
    "wayland": (
        ["--socket=wayland"],
        "Wayland display socket"),
    "x11": (
        ["--socket=x11"],
        "X11 fallback socket (prefer wayland)"),
    # Declared-only in SDK 1.0 (see module docstring).
    "camera": ([], "Camera access (declared-only in SDK 1.0)"),
    "microphone": ([], "Microphone access (declared-only)"),
    "bluetooth": ([], "Bluetooth access (declared-only)"),
    "location": ([], "Location access (declared-only)"),
    "background": (
        [], "Background execution (declared-only; use a "
            "systemd user service for native apps)"),
}

DECLARED_ONLY = {"camera", "microphone", "bluetooth",
                 "location", "background"}

# Hard deny: privilege-escalation shaped requests.
DENIED = {
    "root": "applications never run as root; use Polkit "
            "for specific privileged operations",
    "sudo": "sudo requests are refused; use Polkit",
    "admin": "administrator access is refused; use Polkit "
             "for specific operations",
    "polkit": "requesting the polkit broker directly is "
              "refused",
    "kernel": "kernel access is refused",
    "filesystem:host": "whole-host filesystem access is "
                       "refused; declare a narrower scope",
    "filesystem:/": "root filesystem access is refused",
    "host": "host access is refused",
}


def validate_permissions(permissions):
    """Lint a declared permission list.

    Returns {errors, warnings, known, flatpak_args}.
    Errors must be fixed before packaging; warnings are
    review notes (declared-only scopes, home write)."""
    errors, warnings = [], []
    flatpak_args = []
    seen = set()
    for perm in permissions or []:
        if not isinstance(perm, str) or not perm.strip():
            errors.append(f"invalid permission entry: "
                          f"{perm!r}")
            continue
        perm = perm.strip()
        if perm in seen:
            warnings.append(f"duplicate permission: {perm}")
            continue
        seen.add(perm)
        if perm in DENIED:
            errors.append(f"permission {perm!r} denied: "
                          f"{DENIED[perm]}")
            continue
        if perm not in PERMISSIONS:
            errors.append(
                f"unknown permission {perm!r} (known: "
                f"{', '.join(sorted(PERMISSIONS))})")
            continue
        args, _desc = PERMISSIONS[perm]
        flatpak_args.extend(args)
        if perm in DECLARED_ONLY:
            warnings.append(
                f"{perm!r} is declared-only in SDK 1.0: no "
                f"sandbox mapping yet — it will be reviewed "
                f"before catalog listing")
        if perm == "filesystem:home":
            warnings.append(
                "'filesystem:home' grants broad write "
                "access; prefer an xdg-* scope or :ro")
    return {"errors": errors, "warnings": warnings,
            "known": sorted(seen & set(PERMISSIONS)),
            "flatpak_args": flatpak_args,
            "valid": not errors}


def flatpak_finish_args(permissions):
    result = validate_permissions(permissions)
    return result["flatpak_args"]


def describe(permission):
    spec = PERMISSIONS.get(permission)
    if not spec:
        return None
    return {"permission": permission, "description": spec[1],
            "flatpak_args": spec[0],
            "declared_only": permission in DECLARED_ONLY}
