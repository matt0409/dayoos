#!/bin/bash
# Phase 16: release identity in /etc/os-release (derivative branding).
# Runs INSIDE the chroot. Version/codename arrive via /tmp/dayo-meta
# (copied by build.sh before hooks); the meta dir is removed after.
set -e
META=/tmp/dayo-meta
VERSION_ID="1.0.0"
CODENAME="Aurora"
CHANNEL="development"
if [ -f "$META/VERSION" ]; then
    VERSION_ID=$(head -1 "$META/VERSION" | tr -d '[:space:]')
fi
if [ -f "$META/build.conf" ]; then
    # build.conf only contains simple KEY="value" assignments.
    . "$META/build.conf"
    CODENAME="${DAYOOS_CODENAME:-Aurora}"
    CHANNEL="${DAYOOS_CHANNEL:-development}"
fi
cat > /etc/os-release <<OSREL
NAME="Dayo OS"
PRETTY_NAME="Dayo OS ${VERSION_ID} \"${CODENAME}\" (${CHANNEL})"
ID=dayoos
ID_LIKE=debian
VERSION_ID="${VERSION_ID}"
VERSION_CODENAME="${CODENAME}"
BUILD_CHANNEL="${CHANNEL}"
HOME_URL="https://github.com/matt0409/dayoos"
BUG_REPORT_URL="https://github.com/matt0409/dayoos/issues"
OSREL
# systemd's ID must stay discoverable; ID_LIKE preserves apt/tooling compat.
rm -rf "$META"
