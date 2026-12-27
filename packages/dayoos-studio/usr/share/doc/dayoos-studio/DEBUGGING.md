# Debugging & diagnostics

- **Problems panel** aggregates py_compile errors and
  manifest validation errors for the whole project.
- **Build output** is shown verbatim (SDK captures
  stdout/stderr); build errors are classified locally
  by `dayo-studio ai-error "<output>"`.
- **Runtime logs**: supervised runs capture combined
  stdout/stderr; `dayo-studio run --timeout N` bounds
  console runs.
- **Debugger**: Studio ships no debugger of its own.
  Python projects can be debugged with `python3 -m pdb`
  or any external tool on the same files; C++/Rust
  templates rely on the system toolchain when present.
- **Dependency validation**: `dayo-studio deps` shows
  undeclared imports and missing declared packages.

Errors always name the failing stage and the next safe
step; nothing is auto-"fixed" silently.
