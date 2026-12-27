#!/bin/bash
# Configure the Flathub remote for the system Flatpak installation so the
# Linux Runtime / App Center works out of the box (after first boot; adding
# the remote needs no network at build time beyond the repo file flatpak
# would fetch - do it here and tolerate failure offline).
set -euo pipefail

if command -v flatpak >/dev/null 2>&1; then
    flatpak remote-add --if-not-exists --system flathub \
        https://dl.flathub.org/repo/flathub.flatpakrepo 2>/dev/null || true
fi
