#!/usr/bin/env python3
"""{{APP_NAME}} — background service worker (template).

Runs as a systemd *user* service. Install copy:
  cp resources/{{SLUG}}.service ~/.config/systemd/user/
  systemctl --user daemon-reload
  systemctl --user enable --now {{SLUG}}.service
The worker ticks quietly and logs to the journal:
  journalctl --user -u {{SLUG}}.service -f
"""
import sys
import time


def tick(index):
    print("{{APP_NAME}} tick %d" % index, flush=True)
    return index + 1


def main(argv=None):
    interval = 60
    index = 0
    try:
        while True:
            index = tick(index)
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
