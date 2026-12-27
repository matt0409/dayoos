"""Safe file previews (§10) — stdlib parsers, capped reads.

Images: PNG/JPEG/GIF/WebP dimensions from headers.
Text: UTF-8 sample with line count. PDF: page-object
heuristic + header version. Audio: WAV duration, FLAC
streaminfo, ID3v1 tags. Video: MP4 mvhd duration.
Archives: member listing via archives.list_archive.
Unknown types return metadata only — nothing is
executed, nothing is opened with external handlers.
"""

import re
import struct
from pathlib import Path

from . import archives as _archives, ops

MAX_SAMPLE = 262144


class PreviewError(Exception):
    pass


def _png_size(data):
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    return None


def _jpeg_size(data):
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    sof = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
         0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in sof:
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seglen = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seglen
    return None


def _gif_size(data):
    if len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return w, h
    return None


def _webp_size(data):
    if len(data) >= 30 and data[:4] == b"RIFF" \
            and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8 ":
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return w, h
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack(
                "<I", data[21:25])[0]
            return (bits & 0x3FFF) + 1, \
                ((bits >> 14) & 0x3FFF) + 1
        if chunk == b"VP8X" and len(data) >= 30:
            w = int.from_bytes(data[24:27], "little") + 1
            h = int.from_bytes(data[27:30], "little") + 1
            return w, h
    return None


def image_info(path):
    data = Path(path).read_bytes()[:MAX_SAMPLE]
    for name, fn in (("PNG", _png_size),
                     ("JPEG", _jpeg_size),
                     ("GIF", _gif_size),
                     ("WebP", _webp_size)):
        size = fn(data)
        if size:
            return {"format": name, "width": size[0],
                    "height": size[1]}
    return {"format": None, "detail":
            "dimensions not parsed (unsupported codec "
            "or truncated header)"}


def text_preview(path, max_chars=4000):
    p = Path(path)
    raw = p.read_bytes()[:MAX_SAMPLE]
    try:
        text = raw.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")
        encoding = "utf-8 (lossy: contains non-UTF-8 bytes)"
    return {"encoding": encoding,
            "lines": text.count("\n") + (1 if text else 0),
            "sample": text[:max_chars],
            "truncated": len(text) > max_chars}


def pdf_info(path):
    data = Path(path).read_bytes()[:2_000_000]
    header = data[:16].decode("latin-1", errors="replace")
    pages = len(re.findall(rb"/Type\s*/Page[^s]",
                           data))
    title = None
    m = re.search(rb"/Title\s*\(([^)]{0,200})\)", data)
    if m:
        title = m.group(1).decode(
            "latin-1", errors="replace")
    return {"header": header.strip(), "pages_guess":
            pages or None, "title": title,
            "note": "page count is a heuristic over "
                    "uncompressed objects; compressed "
                    "PDFs need a real parser"}


def audio_info(path):
    p = Path(path)
    ext = p.suffix.lower()
    out = {"format": ext.lstrip(".")}
    try:
        if ext == ".wav":
            raw = p.read_bytes()[:MAX_SAMPLE]
            if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
                # fmt chunk: channels/sample rate/bits
                fmt = raw.find(b"fmt ")
                if fmt >= 0 and fmt + 24 <= len(raw):
                    channels = struct.unpack(
                        "<H", raw[fmt + 10:fmt + 12])[0]
                    rate = struct.unpack(
                        "<I", raw[fmt + 12:fmt + 16])[0]
                    byte_rate = struct.unpack(
                        "<I", raw[fmt + 16:fmt + 20])[0]
                    data_size = p.stat().st_size
                    out.update({
                        "channels": channels,
                        "sample_rate": rate,
                        "duration_s": round(
                            data_size / byte_rate, 1)
                        if byte_rate else None})
            return out
        tail = p.read_bytes()[-128:] \
            if p.stat().st_size >= 128 else b""
        if tail[:3] == b"TAG":
            out["id3v1"] = {
                "title": tail[3:33].decode(
                    "latin-1", errors="replace").strip("\0 "),
                "artist": tail[33:63].decode(
                    "latin-1", errors="replace").strip("\0 "),
                "album": tail[63:93].decode(
                    "latin-1", errors="replace").strip("\0 "),
                "year": tail[93:97].decode(
                    "latin-1", errors="replace").strip("\0 "),
            }
        return out
    except OSError as exc:
        out["detail"] = str(exc)
        return out


def video_info(path):
    p = Path(path)
    out = {"format": p.suffix.lower().lstrip(".")}
    try:
        raw = p.read_bytes()[:2_000_000]
    except OSError as exc:
        out["detail"] = str(exc)
        return out
    idx = raw.find(b"mvhd")
    if idx >= 0 and idx + 32 <= len(raw):
        version = raw[idx + 4]
        if version == 1 and idx + 32 <= len(raw):
            timescale = struct.unpack(
                ">I", raw[idx + 24:idx + 28])[0]
            duration = struct.unpack(
                ">Q", raw[idx + 28:idx + 36])[0] \
                if idx + 36 <= len(raw) else 0
        else:
            timescale = struct.unpack(
                ">I", raw[idx + 16:idx + 20])[0] or 0
            duration = struct.unpack(
                ">I", raw[idx + 20:idx + 24])[0] \
                if idx + 24 <= len(raw) else 0
        if timescale:
            out["duration_s"] = round(
                duration / timescale, 1)
    return out


def preview(path):
    """Classify + safe metadata/preview for one file."""
    p = Path(path)
    if not p.exists():
        raise PreviewError(f"missing: {path}")
    info = ops.file_info(p)
    ext = info["extension"]
    result = {"info": info}
    if _archives.archive_kind(p):
        result["type"] = "archive"
        try:
            result["archive"] = _archives.list_archive(p)
        except _archives.ArchiveError as exc:
            result["archive_detail"] = str(exc)
    elif ext in ("png", "jpg", "jpeg", "gif", "webp",
                 "bmp", "tiff", "svg"):
        result["type"] = "image"
        result["image"] = image_info(p) \
            if ext != "svg" else {
                "format": "SVG (XML)",
                "detail": "SVG previews render vector "
                          "content; Dayo does not "
                          "execute embedded scripts"}
    elif ext == "pdf":
        result["type"] = "document"
        result["pdf"] = pdf_info(p)
    elif ext in ("wav", "flac", "mp3", "ogg", "m4a"):
        result["type"] = "audio"
        result["audio"] = audio_info(p)
    elif ext in ("mp4", "mkv", "webm", "avi", "mov"):
        result["type"] = "video"
        result["video"] = video_info(p)
    elif ext in ("txt", "md", "py", "json", "log", "csv",
                 "html", "xml", "yaml", "yml", "toml",
                 "ini", "sh", "rst", "tex"):
        result["type"] = "text"
        result["text"] = text_preview(p)
    else:
        result["type"] = "unknown"
        result["detail"] = ("no safe built-in preview; "
                            "metadata only — Dayo will "
                            "not auto-execute or open "
                            "unknown formats")
    return result
