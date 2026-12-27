# Getting started with Dayo Studio

1. **Explore templates**: `dayo-studio templates`
   lists Phase 20 SDK templates and the three Studio
   visual templates.
2. **Create a project**: `dayo-studio new "Name"
   --template visual-qt-app --dir ~/projects`.
3. **Design**: open the folder in Dayo Development
   Studio (GUI) → Designer tab. Add components from the
   palette, select them, apply X/Y/width/height/text.
   Save design, then **Generate code**.
4. **Logic**: edit `src/main.py` (yours) and the USER
   block in `src/ui_*.py` (preserved across
   regenerations).
5. **Build & test**: `dayo-studio build .` then
   `dayo-studio test .`.
6. **Package**: `dayo-studio validate .` then
   `dayo-studio package deb . --out dist/`.

Developer machine requirements are reported by
`dayo-studio doctor` (SDK tools, PyQt6, git, dpkg-deb,
builders). Missing tools degrade honestly — Studio
never simulates a build.
