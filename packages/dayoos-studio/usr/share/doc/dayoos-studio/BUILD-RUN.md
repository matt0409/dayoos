# Build, run & test

Studio delegates to the Phase 20 SDK ladder:

1. `build.command` from dayo.json (your explicit command)
2. `Makefile` (`make` target) when present
3. Python `compileall` of `src/` (fallback)

`dayo-studio build <project>` validates the manifest
first. Build-system detection also reports
CMake/Meson/Cargo/Gradle/Flutter markers and whether
each toolchain exists on this machine — a missing
toolchain is reported, never faked.

## Running

`dayo-studio run <project>` runs the entry point
unprivileged with cwd=project and a scrubbed
environment (sudo/polkit variables stripped). GUI
entries without a display say so instead of pretending
to launch. The GUI supervises sessions with stop +
captured output; console entries run bounded with a
timeout.

## Testing & cleaning

`dayo-studio test <project>` uses `test.command` or
unittest discovery. `dayo-studio clean <project>`
removes only in-project artifacts (build/, dist/,
__pycache__).
