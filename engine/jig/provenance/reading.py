"""The mark read back from a file (docs/architecture/safeguards/generated-media.md): a picture's
XMP or comment, an EXR's header, a WAV's `INFO`, a video's or sound's tags as FFprobe gives them.
Only what's needed is read: a picture's chunks before its pixels, an EXR's header, a WAV's chunk
headers and `INFO`."""

from __future__ import annotations

import io
import re
import struct
from collections.abc import Mapping
from html import unescape
from pathlib import Path
from typing import Any, BinaryIO

from PIL import Image

from .mark import Made, from_words, kind_of, names, ours


def from_xmp(text: str | bytes | None) -> Made | None:
    """The mark in an XMP packet: IPTC's DigitalSourceType, as an attribute or an element, and
    AISystemUsed. Another program's is read too, its packet kept to be carried as it was
    written. None when it says nothing of a model."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    if not text:
        return None
    found = re.search(r'DigitalSourceType(?:="([^"]*)"|>([^<]*)<)', text)
    kind = kind_of(found[1] or found[2] or "") if found else None
    if kind is None:
        return None
    used = re.search(r'AISystemUsed(?:="([^"]*)"|>([^<]*)<)', text)
    models = names(unescape(used[1] or used[2] or "")) if used else ()
    return Made(kind, models, None if ours("XML:com.adobe.xmp", text) else text)


def from_header(header: Mapping[str, Any]) -> Made | None:
    """The mark in an EXR's header attributes."""
    if kind := kind_of(str(header.get("digitalSourceType", ""))):
        return Made(kind, names(str(header.get("aiSystemUsed", ""))))
    return from_words(str(header.get("comments", "")))


def from_tags(tags: Mapping[str, Any]) -> Made | None:
    """The mark in a media file's tags, as FFprobe gives them (any case)."""
    lower = {str(k).lower(): str(v) for k, v in tags.items()}
    if kind := kind_of(lower.get("digital_source_type", "")):
        return Made(kind, names(lower.get("ai_system_used", "")))
    return from_words(lower.get("comment"))


def text(data: bytes) -> str:
    """A WAV's `INFO` text: UTF-8 as JIG writes it, else Latin-1 as older programs do."""
    data = data.rstrip(b"\0")
    try:
        return data.decode()
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _wav_words(stream: BinaryIO) -> Made | None:
    """The mark in a WAV's `LIST` `INFO` ICMT, its chunks walked by their sizes, so only their
    headers and INFO are read."""
    stream.seek(12)
    while len(head := stream.read(8)) == 8:
        kind, size = head[:4], struct.unpack("<I", head[4:])[0]
        if kind == b"LIST" and size < 1 << 20:
            body = stream.read(size)
            if body[:4] == b"INFO":
                at = 4
                while at + 8 <= len(body):
                    key, n = body[at : at + 4], struct.unpack("<I", body[at + 4 : at + 8])[0]
                    if key == b"ICMT" and (made := from_words(text(body[at + 8 : at + 8 + n]))):
                        return made
                    at += 8 + n + (n % 2)
            stream.seek(size % 2, 1)
        else:
            stream.seek(size + (size % 2), 1)
    return None


def _of(stream: BinaryIO) -> Made | None:
    start = stream.read(16)
    stream.seek(0)
    if start[:4] == b"RIFF" and start[8:12] == b"WAVE":
        return _wav_words(stream)
    from .. import exr  # keep OpenEXR's import off what never reads one

    if exr.is_exr(start):
        return from_header(exr.header(stream))
    with Image.open(stream) as picture:
        info = picture.info
        comment = info.get("Comment")
        return from_xmp(info.get("XML:com.adobe.xmp") or info.get("xmp")) or from_words(
            comment if isinstance(comment, str) else None
        )


def of_bytes(data: bytes) -> Made | None:
    """The mark a file's bytes carry: a picture's, an EXR's or a WAV's; None when it has none or
    can't be read."""
    try:
        return _of(io.BytesIO(data))
    except Exception:  # a file it can't read carries nothing it can tell
        return None


def of_file(path: Path | str) -> Made | None:
    """The mark a file carries (`of_bytes`), reading only what it needs of it."""
    try:
        with open(path, "rb") as stream:
            return _of(stream)
    except Exception:  # a file it can't read carries nothing it can tell
        return None
