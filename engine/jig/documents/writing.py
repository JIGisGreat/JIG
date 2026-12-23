"""What the writers share (docs/nodes/documents/word-documents.md#writing-documents): how a
picture's address is found (`Find`, given by the operation), a picture made one every word processor
takes (PNG, JPEG or GIF) and its size, and a paragraph's text as a writer puts it."""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from dataclasses import dataclass

from .. import images
from .markdown import BREAK, Span

# A picture's address in the Markdown → its bytes and a name with its extension, or None.
Find = Callable[[str], "tuple[bytes, str] | None"]
_KEPT = {"PNG": "png", "JPEG": "jpg", "GIF": "gif"}
_SPACE = re.compile(r"\s+")


@dataclass
class Fitted:
    data: bytes
    ext: str  # png, jpg or gif
    width: int  # pixels
    height: int
    dpi: float


def fitted(found: tuple[bytes, str] | None) -> Fitted | None:
    """A picture found, as PNG, JPEG or GIF (another format made a PNG), or None for what
    Pillow can't read (SVG, EMF): the writer puts its description in its place."""
    if not found:
        return None
    data, name = found
    try:
        with images.opened(data, name) as picture:
            kind = picture.format or ""
            width, height = picture.size
            dpi = picture.info.get("dpi", (96, 96))[0] or 96
            if kind in _KEPT:
                return Fitted(data, _KEPT[kind], width, height, float(dpi))
            out = io.BytesIO()
            mode = "RGBA" if images.transparent(picture) else "RGB"
            picture.convert(mode).save(out, "PNG")
            return Fitted(out.getvalue(), "png", width, height, float(dpi))
    except (images.NotAnImage, OSError, ValueError):
        return None


def runs(spans: list[Span]) -> list[Span]:
    """A paragraph's spans as a writer puts them: runs of space one space (code's kept), none
    at the start or end or after a line break, and empty ones left out."""
    out: list[Span] = []
    gap = False  # whether the text so far ends in space
    for span in spans:
        if span.raw == BREAK:
            out.append(span)
            gap = True
            continue
        if span.image or span.code:
            out.append(span)
            gap = False
            continue
        text = _SPACE.sub(" ", span.text)
        if gap or not out:
            text = text.lstrip()
        if text:
            out.append(Span(text, span.bold, span.italic, span.strike, False, span.link))
            gap = text.endswith(" ")
    while out and not out[-1].raw and not out[-1].image and not out[-1].code:
        last = out[-1]
        last.text = last.text.rstrip()
        if last.text:
            break
        out.pop()
    return out
