"""Dayo Universal Application Compatibility engine.

Linux (native/Flatpak/AppImage/DEB), Windows (Wine prefixes), Android
(Waydroid) and experimental macOS (Darling) runtimes are detected honestly
and managed separately.  See :mod:`dayo_compat.engine`.
"""

SCHEMA_VERSION = 1
ENGINE_VERSION = "1.0.0"

from .engine import (  # noqa: E402,F401
    ANDROID,
    EXPERIMENTAL_LABEL,
    LINUX,
    MACOS,
    WINDOWS,
    CompatError,
    ConfirmationRequired,
    android_apps,
    android_container,
    android_init,
    android_install_apk,
    android_remove_app,
    android_status,
    appimage_info,
    appimage_integrate,
    appimage_launch,
    binder_status,
    compat_home,
    create_wine_prefix,
    deb_arch_supported,
    deb_info,
    deb_install,
    flatpak_install,
    flatpak_list,
    flatpak_remove,
    flatpak_repair,
    flatpak_update,
    flatpak_updates,
    gpu_vendor,
    linux_status,
    list_wine_prefixes,
    macho_info,
    macos_status,
    runtime_status,
    runtime_updates,
    all_statuses,
    wayland_session,
    wine_delete_prefix,
    wine_launch,
    wine_repair,
    wine_run_installer,
    windows_status,
    host_arch,
)

__all__ = [name for name in dir() if not name.startswith("_")]
