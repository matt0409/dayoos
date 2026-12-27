#!/bin/bash
# Remove the live-session user from an INSTALLED target system.
# Run by Calamares shellprocess, chrooted in the target. Idempotent and
# best-effort: the install must not fail because the user was already gone.
set -u

# Only remove the account when the legacy baked-in NOPASSWD sudoers
# file is present. Current images create the live user only in the
# live overlay (live-config), so the unpacked target has neither the
# file nor the account — and a real user who chose the name
# "liveuser" during installation must never be deleted here.
had_sudoers=0
if [ -f /etc/sudoers.d/liveuser ]; then
    had_sudoers=1
    rm -f /etc/sudoers.d/liveuser
fi

if [ "$had_sudoers" = 1 ] && id liveuser >/dev/null 2>&1; then
    userdel -r liveuser 2>/dev/null || userdel liveuser 2>/dev/null || true
    rm -rf /home/liveuser
fi

exit 0
