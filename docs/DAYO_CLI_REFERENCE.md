# `dayo` CLI Reference

The official Dayo developer CLI (Phase 20). All commands
run real operations and propagate failures. Exit codes:
`0` ok · `1` operation failed · `2` usage/not found ·
`3` needs confirmation.

| Command | What it does |
|---|---|
| `dayo --version` | Print SDK version (`dayo 1.0.0 (Dayo SDK)`) |
| `dayo doctor` | Environment diagnostics: 15 tool checks with install hints + templates payload status. Exit 1 only if a core tool (python3/dpkg-deb) is missing |
| `dayo sdk-info` | JSON: versions, languages matrix, API stability, templates |
| `dayo create <name> [--template ID] [--in DIR]` | Generate a project from a template (default `basic-python-qt`). `--list` shows all 12 |
| `dayo validate [dir]` | Full manifest validation (dayo.json, generated AppStream/desktop roundtrip, icon, permissions, entry point) |
| `dayo build [dir]` | `build.command` → Makefile → compileall(src/) fallback; exit code propagated |
| `dayo test [dir]` | `test.command` → else `unittest discover` in `tests/`; failures fail |
| `dayo run [dir]` | Launch the declared entry point (GUI needs display+PyQt6) |
| `dayo clean [dir]` | Remove `build/`, `dist/`, `__pycache__` inside the project only |
| `dayo package [--format deb\|flatpak\|appimage] [dir]` | DEB build (real dpkg-deb) / Flatpak manifest / AppImage metadata staging |
| `dayo install [--yes] <file.deb>` | pkexec dpkg install; without `--yes` refuses (exit 3) |

Project dir defaults to `.`. Logs: build/test output is
streamed to stdout/stderr via the subprocess; JSON
summaries print from the SDK result dicts.

Examples (all verified in the Phase 20 test suite):

```bash
dayo doctor
dayo create "Sys Tool" --template system-utility
dayo validate systool && dayo build systool && dayo test systool
dayo run systool
dayo package --format deb systool
dayo install systool/dist/*.deb        # rc=3 refusal (no --yes)
```
