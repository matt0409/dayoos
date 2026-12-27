# Archive Management

Supported formats follow the tools present on the image:
ZIP (`zipfile` + `unzip`/`zip`), TAR/TAR.GZ/TAR.XZ
(`tarfile`, gzip/xz stdlib), TAR.ZST and 7z when `zstd`/`7z`
binaries exist (the image ships `7zip`). Password-protected
archives: 7z password *prompting* is not performed by Dayo —
encrypted archives are reported as such, and extraction
requires the file to be re-saved unencrypted or handled in a
tool that supports secrets safely. Dayo never stores archive
passwords.

## Create

`dayo-files archive create <out.zip|out.tar.xz|out.7z> <src...> [--level N]`

Streams files (bounded memory), reports progress count, and
supports cancellation. Compression level maps per format.

## List & inspect

`dayo-files archive list <file>` returns member names, sizes,
compression type, member count, and a suspicious-member
report.

## Extract — security model

`dayo-files archive extract <file> <dest> --yes`

Before writing anything, every member is validated:

- **Traversal**: absolute paths and `..` escapes are refused.
- **Links**: symlink/hardlink members pointing outside the
  destination are refused (`link_escape`).
- **Devices/FIFOs**: device nodes and special files are
  refused.
- Suspicious members are reported in the result even when
  extraction proceeds for the safe subset settings you chose.

Extracted files are **never executed**, never auto-opened, and
executable bits from archives are not silently honoured into
your PATH. Integrity: ZIP CRCs are verified by `zipfile`;
`dayo-files archive list` after creation re-reads the file.

## Progress & cancellation

Long extractions stream member-by-member and honour a cancel
event; partially extracted trees are reported with the exact
member count completed.
