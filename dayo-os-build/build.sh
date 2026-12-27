#!/bin/sh
# Assembles index.html from the source fragments, in the required order.
# 00-errors.js must load before the rest so the global error log is in place first.
cd "$(dirname "$0")" && mkdir -p ../dayo-os && cat 01-head.html 00-errors.js 00-auth.js 02-core.js 03-apps1.js 04-apps2.js 05-apps3.js 07-platform.js 08-design2026.js 09-looks.js 10-os2026.js 11-experience.js 12-security.js 13-backup.js 14-monitor.js 15-update.js 16-diagnostics.js 17-theme-studio.js 06-init.js > ../dayo-os/index.html
