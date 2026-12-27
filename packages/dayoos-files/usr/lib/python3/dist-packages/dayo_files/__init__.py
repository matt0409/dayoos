"""Dayo File Manager & Storage Center runtime (Phase 26).

Real filesystem operations over the actual kernel/VFS:
browsing, copy/move/rename/trash, walker + SQLite search,
statvfs/lsblk storage reporting, archive handling with
traversal protection, safe previews, permission
management, and guarded disk operations via udisks2 /
util-linux when present. Dolphin (shipped in the ISO)
remains the KDE file manager; Dayo tools complement it
and share the freedesktop Trash specification. Nothing
here simulates files, disks, or health readings.
"""

FILES_VERSION = "1.0.0"
PACKAGE = "dayoos-files"
