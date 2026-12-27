# Editor & workspace tools

Studio deliberately does not bundle a 100 MB IDE. The
native editor surface edits real project files with
engine-side services:

- **Confined access**: reads/writes stay inside the
  project root (path escapes refused).
- **Diagnostics**: `dayo-studio diagnose <file>` runs
  py_compile; the Problems panel aggregates the whole
  tree.
- **Outline**: AST class/function/import list.
- **Format**: `black` when installed; otherwise a
  labelled whitespace tidy (never claimed as black).
- **Search**: bounded plain-text project search
  (`dayo-studio search <project> <text>`).
- **External editors**: your files are ordinary files;
  open them anywhere — Studio re-reads on click.

Refresh problems after every save (Ctrl+S in the GUI).
