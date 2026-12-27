#!/bin/bash
# Phase 14: secure-by-default firewall for the installed/live system.
# Installs the Dayo default nftables ruleset (inbound deny except
# loopback + established/related, outbound allow) when the stock
# Debian template is still in place, and enables the nftables unit.
# FreshClam is deliberately NOT enabled: signature downloads start
# only when the user enables it in the Security Center/App Center.
# NOTE: hooks run INSIDE the chroot (see build.sh) — absolute paths,
# no $ROOTFS, no nested chroot.
set -e
CONF=/etc/nftables.conf
DEFAULT=/usr/share/dayoos/security/nftables.conf.default
install_default=0
if [ ! -f "$CONF" ]; then
    install_default=1
elif ! grep -q "dayo_filter" "$CONF" 2>/dev/null; then
    # Stock Debian template (flush-only) -> replace with Dayo default.
    install_default=1
fi
if [ "$install_default" = 1 ] && [ -f "$DEFAULT" ]; then
    cp "$DEFAULT" "$CONF"
    chmod 0644 "$CONF"
fi
systemctl enable nftables >/dev/null 2>&1 || true
