"""Dayo Backup & Recovery backend.

Reusable, UI-independent backup engine for Dayo OS (Debian 13 / KDE Plasma).
The desktop application, the ``dayo-backup`` CLI, the systemd scheduler and
the recovery environment all call into this package so backup logic lives in
exactly one place.

Copy backends:
  * ``rsync``  -- preferred when the rsync binary is present (it ships in the
                  Dayo OS image via ``build/packages.list``).
  * ``copy``   -- internal Python copy backend used when rsync is unavailable
                  (or when explicitly requested). Preserves modes, mtimes and
                  symlinks; reports per-file progress; cancellable.

Encrypted, deduplicated snapshot backups are handled by the Borg adapter in
:mod:`dayo_backup.borg_engine`.  Btrfs snapshot support is detected honestly
from the actual root filesystem -- never assumed.
"""

SCHEMA_VERSION = 1
ENGINE_VERSION = "1.0.0"

from .engine import (  # noqa: E402,F401
    BackupError,
    CancelledError,
    ConflictError,
    InsufficientSpaceError,
    IntegrityError,
    UnsupportedError,
    apply_restore,
    available_bytes,
    create_backup,
    create_btrfs_snapshot,
    delete_backup,
    delete_btrfs_snapshot,
    destination_info,
    fs_type,
    is_due,
    list_backups,
    list_btrfs_snapshots,
    load_config,
    load_manifest,
    btrfs_snapshot_status,
    next_run,
    prune_backups,
    retention_plan,
    restore_backup,
    run_due_profiles,
    save_config,
    storage_info,
    tree_size,
    verify_backup,
)

__all__ = [name for name in dir() if not name.startswith("_")]
