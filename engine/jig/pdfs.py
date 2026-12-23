"""PDFs read (docs/nodes/documents/pdfs.md#reading-pdfs): what one is, its text a page at a time,
and a page drawn as a picture, all by PDFium (`pypdfium2`), which reads what browsers read.

PDFium also flattens a form (`flatten`), for Fill PDF Form.

PDFium isn't safe to use from two threads at once, and the operations run these in threads, so
every use holds `_LOCK`. A file that isn't a PDF, or one that needs a password it wasn't given or
was given the wrong one, raises `PdfError`, a message the editor translates."""

from __future__ import annotations

import contextlib
import io
import re
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

from .messages import Said

_LOCK = threading.Lock()
# PDFium's error codes for a password that's missing or wrong, and for a file it can't read.
_PASSWORD = 4
# A PDF's own size unit, a point, is 1/72 of an inch.
POINTS = 72
# The metadata a PDF's Info dictionary has, by the names JIG gives them.
METADATA = {
    "title": "Title",
    "author": "Author",
    "subject": "Subject",
    "keywords": "Keywords",
    "creator": "Creator",
    "producer": "Producer",
    "created": "CreationDate",
    "modified": "ModDate",
}
# D:YYYYMMDDHHmmSS, every part after the year optional, then Z or an offset as +HH'mm'.
_DATE = re.compile(
    r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(?:(Z)|([+-])(\d{2})'?(\d{2})?'?)?"
)
_RANGE = re.compile(r"^(\d+)?\s*(-)?\s*(\d+)?$")


class PdfError(Said, ValueError):
    pass


class WrongPassword(PdfError):
    pass


@contextlib.contextmanager
def opened(path: Path, password: str = "") -> Iterator[pdfium.PdfDocument]:
    """A PDF open to read, holding PDFium for as long as it is."""
    with _LOCK:
        try:
            pdf = pdfium.PdfDocument(path, password=password or None)
        except pdfium.PdfiumError as e:
            if getattr(e, "err_code", None) == _PASSWORD:
                if password:
                    raise WrongPassword("The password for {name} is wrong", name=path.name) from e
                raise WrongPassword("{name} needs a password", name=path.name) from e
            raise PdfError("{name} isn't a PDF JIG can read", name=path.name) from e
        try:
            yield pdf
        finally:
            pdf.close()


def _date(value: str) -> str:
    """A PDF's date as ISO 8601 (2024-03-01T09:30:00-05:00), or as it was if it isn't one."""
    found = _DATE.match(value.strip())
    if not found:
        return value
    year, month, day, hour, minute, second, z, sign, oh, om = found.groups()
    text = f"{year}-{month or '01'}-{day or '01'}"
    if hour is None:
        return text
    text += f"T{hour}:{minute or '00'}:{second or '00'}"
    if z:
        return text + "Z"
    if sign:
        return text + f"{sign}{oh}:{om or '00'}"
    return text


def pages_in(spec: str, count: int, name: str = "The PDF") -> list[int]:
    """Pages from 1 named by `spec`, as a printer's dialog takes them: `1-3, 5, 8-` (8 to the end),
    `-3` (up to 3); empty is every page. In the order given."""
    if not str(spec or "").strip():
        return list(range(1, count + 1))
    pages: list[int] = []
    for part in re.split(r"[,;]", str(spec)):
        part = part.strip()
        if not part:
            continue
        found = _RANGE.match(part)
        if not found or not (found.group(1) or found.group(3)):
            raise PdfError("{part} isn't a page or a range of pages (1-3)", part=part)
        start, dash, end = found.groups()
        first = int(start) if start else 1
        last = (int(end) if end else count) if dash else first
        if first < 1 or last > count or first > last:
            raise PdfError(
                "{name} has pages 1 to {count}, not {part}", name=name, count=count, part=part
            )
        pages.extend(range(first, last + 1))
    return pages


def _encrypted(pdf: pdfium.PdfDocument) -> bool:
    return pdfium_c.FPDF_GetSecurityHandlerRevision(pdf.raw) != -1


def info(path: Path, password: str = "") -> dict[str, Any]:
    """What a PDF is: its pages, its first page's size in points, its metadata (dates as ISO
    8601), its version, whether it's encrypted and whether it has a form to fill."""
    with opened(path, password) as pdf:
        meta = pdf.get_metadata_dict(skip_empty=False)
        width, height = pdf[0].get_size() if len(pdf) else (0.0, 0.0)
        version = pdf.get_version()
        found: dict[str, Any] = {
            "pages": len(pdf),
            "width": round(width, 2),
            "height": round(height, 2),
            **{key: str(meta.get(field) or "") for key, field in METADATA.items()},
            "version": f"{version // 10}.{version % 10}" if version else "",
            "encrypted": _encrypted(pdf),
            "form": pdf.get_formtype() != pdfium_c.FORMTYPE_NONE,
        }
    for key in ("created", "modified"):
        found[key] = _date(found[key])
    return found


def _page_text(page: pdfium.PdfPage) -> str:
    """A page's text in reading order as PDFium finds it, lines ending in a plain new line."""
    textpage = page.get_textpage()
    try:
        text = textpage.get_text_bounded()
    finally:
        textpage.close()
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")


def read(path: Path, pages: str = "", password: str = "") -> dict[str, Any]:
    """The text of a PDF's pages, a string a page in `pages`' order (`pages_in`), and their
    numbers, with how many the PDF has. A page that's a scan has no text: draw it as a picture."""
    with opened(path, password) as pdf:
        count = len(pdf)
        chosen = pages_in(pages, count, path.name)
        texts = []
        for number in chosen:
            page = pdf[number - 1]
            try:
                texts.append(_page_text(page))
            finally:
                page.close()
    return {"texts": texts, "pages": chosen, "count": count}


def text(path: Path, password: str = "") -> str:
    """Every page's text, a blank line between pages."""
    return "\n\n".join(t.strip("\n") for t in read(path, "", password)["texts"])


def render(
    path: Path, page: int = 1, dpi: float = 150.0, password: str = "", fit: int = 0
) -> bytes:
    """A page drawn as a PNG at `dpi` (72 is a pixel a point), or `fit` pixels on its longer
    side, on white, as a viewer shows it, with its annotations and form's fields. One past
    Pillow's pixel limit is refused before it's drawn."""
    with opened(path, password) as pdf:
        count = len(pdf)
        if not 1 <= page <= count:
            raise PdfError(
                "{name} has pages 1 to {count}, not {part}", name=path.name, count=count, part=page
            )
        # A form's fields are drawn only once PDFium has its form, which it reads before pages.
        if pdf.get_formtype() != pdfium_c.FORMTYPE_NONE:
            pdf.init_forms()
        drawn = pdf[page - 1]
        try:
            scale = fit / max(drawn.get_size()) if fit > 0 else dpi / POINTS
            dpi = scale * POINTS
            width, height = (round(side * scale) for side in drawn.get_size())
            limit = Image.MAX_IMAGE_PIXELS or 0
            if limit and width * height > limit:
                raise PdfError(
                    "Page {page} would be {width}×{height} pixels at {dpi} dpi, more than JIG "
                    "draws: lower Resolution",
                    page=page,
                    width=width,
                    height=height,
                    dpi=round(dpi),
                )
            # Its `scale` is any number, though typed as an integer.
            options: dict[str, Any] = {"scale": scale, "may_draw_forms": True}
            picture = drawn.render(**options).to_pil()
        finally:
            drawn.close()
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def flatten(data: bytes) -> bytes:
    """A PDF with its annotations and form's fields drawn into its pages as they appear, so they
    can no longer be changed, and its form gone: PDFium's flattening, which draws each field as
    a viewer shows it."""
    with _LOCK:
        pdf = pdfium.PdfDocument(data)
        try:
            for index in range(len(pdf)):
                page = pdf[index]
                try:
                    pdfium_c.FPDFPage_Flatten(page.raw, pdfium_c.FLAT_NORMALDISPLAY)
                finally:
                    page.close()
            out = io.BytesIO()
            pdf.save(out)
        finally:
            pdf.close()
    return out.getvalue()
