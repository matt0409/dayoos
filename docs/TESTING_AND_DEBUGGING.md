# Testing & Debugging Dayo Applications

## Test with the SDK

```bash
dayo test .          # test.command, else unittest discovery in tests/
```

The generated smoke test asserts: dayo.json loads, the
entry point exists, and Python entries compile
(`py_compile`). Add your own tests under `tests/` — they
run with the project root as top-level package.

Failure honesty: `dayo test` exits non-zero when any test
fails, and `dayo build` exits non-zero when the build
command does. There is no "green by default".

## Debugging

- **Python:** run the entry point directly and read the
  traceback; `python3 -m pdb src/main.py` for a debugger.
  GUI apps: launch inside your session (`dayo run .`) and
  use `print`/journal output while developing.
- **Crash reports:** Dayo's crash reporting (Phase 19,
  CRASH-REPORTING.md) lists real crashes via coredumpctl/
  journal segfault lines — `dayo-maintenance crashes`.
- **Native tools (host installs, detected by `dayo doctor`):**
  gdb for C/C++, `journalctl --user -u <unit>` for services,
  `systemctl --user status`.
- **Build diagnostics:** `dayo doctor` first — most
  "build failures" are a missing toolchain, and doctor
  names it with the install command.

## Profiling

- CPU/memory: Phase 13 Performance Center shows live
  system load; per-app, use `python3 -m cProfile` or
  `perf`/valgrind on the host where installed (doctor
  reports presence; the SDK never claims a profiler it
  did not run).

## Validation as a test gate

Before packaging, always:

```bash
dayo validate .     # manifest, icon, permissions, entry point
dayo test .         # your suite
dayo package .      # refuses if validation fails
```

`validate` is the same gate catalog review uses
(DEVELOPER_FAQ.md) — passing it locally is the fastest
way to a reviewable package.
