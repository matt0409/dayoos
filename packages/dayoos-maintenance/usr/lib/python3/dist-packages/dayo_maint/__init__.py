"""Dayo Maintenance — system health, maintenance, recovery (Phase 19).

Long-term reliability framework reusing the earlier Dayo
engines (Performance 13, Devices 9, Updates 11, Backup 6,
Security 14) instead of duplicating them: real-time and
historical health (no aggregate score), a safe maintenance
task engine with dry-run plans and measurement, detection-
first guided recovery (backup point → confirm → allowlisted
repair via pkexec → verify → log), boot-entry inspection,
redacted diagnostics export, crash metadata (no personal
content), support-lifecycle reporting without invented
dates, kernel/storage maintenance guidance, and a real
systemd-user-timers scheduler. Destructive operations are
never automatic.
"""

__version__ = "1.0.0"
__all__ = ["engine", "config", "health", "tasks", "recovery",
           "boot", "diagnostics", "crash", "lifecycle", "kernel",
           "storage", "scheduler", "notify"]
