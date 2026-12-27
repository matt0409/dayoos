#!/bin/bash
# Write the installed-package manifest for support/debugging.
set -euo pipefail

mkdir -p /usr/share/dayoos
dpkg-query -W -f='${Package}\t${Version}\n' > /usr/share/dayoos/manifest.txt
cat /etc/os-release > /usr/share/dayoos/os-release
