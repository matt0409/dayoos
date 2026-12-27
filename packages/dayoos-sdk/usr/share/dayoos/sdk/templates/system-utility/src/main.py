#!/usr/bin/env python3
"""{{APP_NAME}} — system utility (CLI).

Reports real system information: via the Dayo SDK System
Information API when installed, else straight from /proc.
Exit code 0 only when the report was produced."""
import argparse
import json
import sys


def collect():
    try:
        from dayo_sdk import systeminfo
        return systeminfo.overview()
    except ImportError:
        import os, platform
        from pathlib import Path
        load = Path("/proc/loadavg").read_text().split()[:3]
        return {"loadavg_1_5_15": load,
                "cores": os.cpu_count(),
                "kernel": platform.release(),
                "detail": "dayo_sdk absent — /proc fallback"}

def main(argv=None):
    parser = argparse.ArgumentParser(prog="{{SLUG}}")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of text")
    args = parser.parse_args(argv)
    report = collect()
    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        for key in ("detail", "kernel", "cores"):
            if key in report:
                print(f"{key}: {report[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
