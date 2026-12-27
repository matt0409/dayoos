# File Preview

`dayo-files preview <path>` (and Properties in the GUI) gives
a **safe, capped** preview using only stdlib parsers:

- **Images**: PNG/JPEG/GIF/WebP dimensions from headers
  (no decoding, no execution). SVG is labelled XML; Dayo does
  not execute embedded scripts.
- **Text**: UTF-8 sample with encoding note and line count;
  reads are capped (256 KiB sample, first 4000 chars shown).
  Non-UTF-8 bytes are lossy-flagged.
- **PDF**: header version, conservative page-object count
  heuristic (labelled as a heuristic — compressed PDFs need a
  real parser), and metadata title when present.
- **Audio**: WAV channels/sample-rate/duration, ID3v1 tags.
- **Video**: MP4 `mvhd` duration when present.
- **Archives**: member listing via the archive module.
- **Unknown types**: metadata only. Dayo will not auto-open,
  execute, or guess-render unknown formats.

Previews never trigger external handlers, never run embedded
code, and never read beyond their caps — a hostile file can
waste at most the capped read. Rendering actual image/PDF/
media playback is Dolphin's/your chosen viewer's job, on your
explicit open.

Recent files: previews (and opens) record the path in the
recent list (`~/.config/dayoos/files.json`) — paths only.
