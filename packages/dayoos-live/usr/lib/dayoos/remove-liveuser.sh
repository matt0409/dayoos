#!/bin/bash
# Remove the live-session user from an INSTALLED target system.
# Run by Calamares shellprocess, chrooted in the target. Idempotent and
# best-effort: the install must not fail because the user was already gone.
set -u

rm -f /etc/sudoers.d/liveuser

if id liveuser >/dev/null 2>&1; then
    userdel -r liveuser 2>/dev/null || userdel liveuser 2>/dev/null || true
fi

rm -rf /home/liveuser
exit 0
