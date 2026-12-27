#!/bin/bash
# Slim the image: caches, docs, and leftover package lists.
set -euo pipefail

rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
rm -rf /usr/share/doc/* /usr/share/man/* /usr/share/info/*
rm -rf /tmp/* /var/tmp/*
find /var/log -type f -delete 2>/dev/null || true
apt-get clean 2>/dev/null || true
