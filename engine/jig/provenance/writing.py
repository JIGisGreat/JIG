"""The mark written into a file (docs/architecture/safeguards/generated-media.md), as each format
takes it. JIG writes its own mark again where it finds one, but never replaces what a person or
another program wrote in the same fields (a comment, an XMP packet): its own is added only where
there's none. Another program's mark is carried as it was written (`Made.packet`)."""

from __future__ import annotations

import re
import struct
import zlib
from collections.abc import Mapping
from html import escape
from typing import Any

from PIL import Image

from .mark import SOFTWARE, Made, listed, ours
from .reading import text

_SOFTWARE_TAG = 0x0131  # EXIF's Software
_PNG = b"\x89PNG\r\n\x1a\n"
_XMP_KEY = "XML:com.adobe.xmp"
_TEXT = (b"tEXt", b"zTXt", b"iTXt")
# An EXR header's attributes of the mark.
EXR_KEYS = ("comments", "software", "digitalSourceType", "aiSystemUsed")


def xmp(made: Made) -> str:
    """The mark as an XMP packet: CreatorTool, IPTC's DigitalSourceType and AISystemUsed; another
    program's as it wrote it."""
    if made.packet is not None:
        return made.packet
    return (
        '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
        'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
        f'xmp:CreatorTool="{escape(SOFTWARE)}" '
        f'Iptc4xmpExt:DigitalSourceType="{made.source_type}" '
        f'Iptc4xmpExt:AISystemUsed="{escape(listed(made.models))}"/>'
        '</rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    )


def bare(packet: str) -> bool:
    """Whether an XMP packet is JIG's mark and nothing else, of any JIG's version."""
    from .reading import from_xmp

    found = from_xmp(packet)
    if found is None or found.foreign:
        return False
    tool = re.compile(r'xmp:CreatorTool="[^"]*"')
    return tool.sub("", packet) == tool.sub("", xmp(found))


def fields(made: Made) -> dict[str, str]:
    """The mark's text fields by name, JIG's own; another program's is its packet alone."""
    if made.foreign:
        return {_XMP_KEY: xmp(made)}
    found = {"Software": SOFTWARE, "Comment": made.words, _XMP_KEY: xmp(made)}
    if made.models:
        found["Source"] = listed(made.models)
    return found


# ── PNG ──────────────────────────────────────────────────────────────────────


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _itxt(key: str, value: str) -> bytes:
    """An uncompressed `iTXt` chunk, its text UTF-8, so no name is mangled."""
    return _chunk(b"iTXt", key.encode("latin-1") + b"\0\0\0\0\0" + value.encode())


def _png_text(kind: bytes, body: bytes) -> tuple[str, str]:
    """A text chunk's keyword and text, whichever of the three kinds it is."""
    key, _, rest = body.partition(b"\0")
    if kind == b"tEXt":
        return key.decode("latin-1"), rest.decode("latin-1")
    if kind == b"zTXt":
        return key.decode("latin-1"), zlib.decompress(rest[1:]).decode("latin-1")
    flag, rest = rest[:1], rest[2:]
    rest = rest.split(b"\0", 2)[-1]  # past its language and translated keyword
    return key.decode("latin-1"), (zlib.decompress(rest) if flag == b"\1" else rest).decode()


def _png(data: bytes, made: Made) -> bytes:
    """A PNG with the mark's chunks before its first `IDAT` (so a reader finds them without
    decoding the picture). JIG's own mark there before is dropped, in any kind of text chunk;
    a field someone else wrote stays, and JIG's isn't added beside it."""
    chunks: list[tuple[bytes, bytes, bytes]] = []  # kind, body, the whole chunk
    at = 8
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at : at + 8])
        chunks.append((kind, data[at + 8 : at + 8 + size], data[at : at + 12 + size]))
        at += 12 + size
        if kind == b"IEND":
            break
    texts: dict[int, tuple[str, str]] = {}
    for i, (kind, body, _) in enumerate(chunks):
        if kind in _TEXT:
            try:
                texts[i] = _png_text(kind, body)
            except (zlib.error, UnicodeDecodeError, IndexError):
                continue
    ours_here = any(ours(k, v) for k, v in texts.values() if k != "Source")
    dropped = {i for i, (k, v) in texts.items() if ours(k, v) or (k == "Source" and ours_here)}
    theirs = {k for i, (k, _) in texts.items() if i not in dropped}
    mark = [_itxt(k, v) for k, v in fields(made).items() if k not in theirs]
    out = [data[:8]]
    for i, (kind, _, whole) in enumerate(chunks):
        if kind in (b"IDAT", b"IEND") and mark:
            out += mark
            mark = []
        if i not in dropped:
            out.append(whole)
    return b"".join(out)


# ── WAV ──────────────────────────────────────────────────────────────────────


def _info(body: bytes) -> list[tuple[bytes, bytes]]:
    """A `LIST` `INFO` chunk's fields, in order."""
    found, at = [], 4
    while at + 8 <= len(body):
        key, n = body[at : at + 4], struct.unpack("<I", body[at + 4 : at + 8])[0]
        found.append((key, body[at + 8 : at + 8 + n]))
        at += 8 + n + (n % 2)
    return found


def _wav(data: bytes, made: Made) -> bytes:
    """A WAV with the mark (ICMT, ISFT) in its `LIST` `INFO` chunk: its own, if it has one, JIG's
    fields there before replaced and another's kept, else one added after its chunks."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE" or made.foreign:
        return data
    chunks, at = [], 12
    while at + 8 <= len(data):
        kind, size = data[at : at + 4], struct.unpack("<I", data[at + 4 : at + 8])[0]
        chunks.append((kind, data[at + 8 : at + 8 + size]))
        at += 8 + size + (size % 2)
    info = next((i for i, (k, b) in enumerate(chunks) if k == b"LIST" and b[:4] == b"INFO"), None)
    given = _info(chunks[info][1]) if info is not None else []
    kept = [(k, v) for k, v in given if not ours(k.decode("latin-1"), text(v))]
    have = {k for k, _ in kept}
    for key, value in ((b"ICMT", made.words), (b"ISFT", SOFTWARE)):
        if key not in have:
            kept.append((key, value.encode() + b"\0"))
    body = b"INFO" + b"".join(
        k + struct.pack("<I", len(v)) + v + (b"\0" if len(v) % 2 else b"") for k, v in kept
    )
    if info is None:
        chunks.append((b"LIST", body))
    else:
        chunks[info] = (b"LIST", body)
    out = b"WAVE" + b"".join(
        k + struct.pack("<I", len(b)) + b + (b"\0" if len(b) % 2 else b"") for k, b in chunks
    )
    return b"RIFF" + struct.pack("<I", len(out)) + out


# ── EXR, JPEG and WebP, video and sound ──────────────────────────────────────


def exr_header(made: Made | None, given: Mapping[str, Any] | None = None) -> dict[str, str]:
    """The header attributes an EXR carries: the mark's already in `given` (the header it came
    with) as they were written, and the mark's own only where `given` has none."""
    given = given or {}
    found = {k: str(given[k]) for k in EXR_KEYS if k in given}
    if made is None:
        return found
    own = {"digitalSourceType": made.source_type, "aiSystemUsed": listed(made.models)}
    if not made.foreign:
        own = {"comments": made.words, "software": SOFTWARE, **own}
    # JIG's own mark is written again; a comment or software someone else gave is kept.
    jigs = any(ours(k, found.get(k, "")) for k in ("comments", "software"))
    for k, v in own.items():
        mine = ours(k, found[k]) if k in ("comments", "software") and k in found else jigs
        if k not in found or mine:
            found[k] = v
    return found


def pillow_options(made: Made | None) -> dict[str, Any]:
    """What Pillow saves a JPEG or WebP with to keep the mark: its XMP, and EXIF's Software
    when it's JIG's own."""
    if made is None:
        return {}
    if made.foreign:
        return {"xmp": xmp(made).encode()}
    exif = Image.Exif()
    exif[_SOFTWARE_TAG] = SOFTWARE
    return {"xmp": xmp(made).encode(), "exif": exif.tobytes()}


def media_tags(made: Made | None) -> list[str]:
    """FFmpeg's arguments that write the mark into a saved video or sound."""
    if made is None:
        return []
    tags = {"digital_source_type": made.source_type, "ai_system_used": listed(made.models)}
    if not made.foreign:
        tags = {"comment": made.words, **tags}
    return [a for k, v in tags.items() for a in ("-metadata", f"{k}={v}")]


def stamped(data: bytes, made: Made | None) -> bytes:
    """A file's bytes with the mark written in: a PNG's or a WAV's chunks, an EXR's header (as it
    was when it carries it already). Anything else, or no mark, is as it was."""
    if made is None:
        return data
    if data.startswith(_PNG):
        return _png(data, made)
    if data[:4] == b"RIFF":
        return _wav(data, made)
    from .. import exr  # keep OpenEXR's import off what never writes one

    if exr.is_exr(data):
        given = exr.header(data)
        wanted = exr_header(made, given)
        if all(str(given.get(k)) == v for k, v in wanted.items()):
            return data
        return exr.with_header(data, wanted)
    return data
