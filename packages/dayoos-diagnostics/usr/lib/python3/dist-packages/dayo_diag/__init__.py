"""Dayo System Diagnostics runtime (Phase 27).

Unified, honest system monitoring/diagnostics over the
live kernel interfaces (/proc, /sys), systemd tools
(systemctl/journalctl/systemd-analyze when the bus is
available), and the Phase 19/20/25/26 engines
(performance parsers, maintenance health/crash/logs/
notify, device inventory, storage/SMART). No monitoring
daemon, no simulated readings, no health score computed
from missing data: every area reports normal / warning /
critical / unknown / not_supported with evidence.
"""

__version__ = "1.0.0"
PACKAGE = "dayoos-diagnostics"
