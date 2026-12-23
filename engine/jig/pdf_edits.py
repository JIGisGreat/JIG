"""PDFs changed (docs/nodes/documents/pdfs.md#changing-pdfs) by pypdf: merged, split, pages taken
out or turned, metadata set, and encrypted. Each change reads its PDFs and gives the new PDF's
bytes, which the operations write: nothing here writes a file.

An encrypted PDF is written encrypted as it was (`Lock`): the same passwords open it, each with the
rights it had, whichever was given, so a change never leaves a protected PDF open or locks out
those who had a password; Encrypt PDF changes that. A file pypdf can't read, or a password that's
missing or wrong, raises `pdfs.PdfError`, a message the editor translates."""

from __future__ import annotations

import contextlib
import io
import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pypdf import PasswordType, PdfReader, PdfWriter
from pypdf._encryption import Encryption
from pypdf.constants import UserAccessPermissions as Allow
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, ByteStringObject, DictionaryObject, NameObject

from .pdfs import METADATA, PdfError, WrongPassword, pages_in

# The Info dictionary's dates, which JIG reads and writes as ISO 8601.
_DATES = ("created", "modified")
# Which of the permissions PDF has each of Encrypt PDF's switches takes away.
_PERMISSIONS = {
    "printing": Allow.PRINT | Allow.PRINT_TO_REPRESENTATION,
    "copying": Allow.EXTRACT | Allow.EXTRACT_TEXT_AND_GRAPHICS,
    "changes": Allow.MODIFY | Allow.ADD_OR_MODIFY | Allow.FILL_FORM_FIELDS | Allow.ASSEMBLE_DOC,
}
ANGLES = (90, 180, 270)


@contextlib.contextmanager
def guarded(name: str) -> Iterator[None]:
    """pypdf's errors on a file it can't read, or reads but can't change, as `PdfError`: a
    damaged PDF fails in more ways than pypdf names."""
    try:
        yield
    except PdfError:
        raise
    except (PyPdfError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise PdfError("{name} isn't a PDF JIG can change: {error}", name=name, error=e) from e


@dataclass(frozen=True)
class Lock:
    """How a PDF was encrypted, to write another so: its security handler, holding the key it
    was opened with, and its Encrypt dictionary, which keeps both passwords and the rights. pypdf
    has no call for this, so it's set on the writer as `PdfWriter.encrypt` sets it."""

    encryption: Encryption
    entry: DictionaryObject

    def seal(self, writer: PdfWriter) -> None:
        entry = DictionaryObject({NameObject(k): v.get_object() for k, v in self.entry.items()})
        writer._encryption = self.encryption
        writer._add_object(entry)
        writer._encrypt_entry = entry
        # The key is tied to the first half of the file's ID (before AES-256), so it's kept.
        fresh = ByteStringObject(secrets.token_bytes(16))
        writer._ID = ArrayObject((ByteStringObject(self.encryption.id1_entry), fresh))


def opened(path: Path, password: str = "") -> tuple[PdfReader, Lock | None]:
    """A PDF read, decrypted with `password` if it needs one, and how it was encrypted, to
    write it so again: None when it wasn't."""
    with guarded(path.name):
        reader = PdfReader(path)
        if not reader.is_encrypted:
            return reader, None
        if reader.decrypt("") == PasswordType.NOT_DECRYPTED:
            if not password:
                raise WrongPassword("{name} needs a password", name=path.name)
            if reader.decrypt(password) == PasswordType.NOT_DECRYPTED:
                raise WrongPassword("The password for {name} is wrong", name=path.name)
        found = reader._encryption
        entry = reader.trailer["/Encrypt"].get_object()
        if found is None or not isinstance(entry, DictionaryObject):
            raise PdfError(
                "{name} isn't a PDF JIG can change: {error}", name=path.name, error="no Encrypt"
            )
        return reader, Lock(found, entry)


def written(writer: PdfWriter, lock: Lock | None = None) -> bytes:
    """A PDF's bytes, encrypted as `lock` says when there's one."""
    if lock:
        lock.seal(writer)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def encrypted(writer: PdfWriter, password: str, owner: str, allow: int = -1) -> bytes:
    """A PDF's bytes encrypted with AES-256, when there's a password: `owner` opens it with
    every right, `password` with those `allow` gives."""
    if password or owner:
        flags = Allow(allow & Allow.all())
        writer.encrypt(password, owner or password, permissions_flag=flags, algorithm="AES-256")
    return written(writer)


def sealed(data: bytes, lock: Lock | None) -> bytes:
    """A PDF's bytes encrypted as `lock` says, when there's one."""
    if not lock:
        return data
    return written(PdfWriter(clone_from=PdfReader(io.BytesIO(data))), lock)


def merge(paths: list[Path], password: str = "") -> bytes:
    """PDFs' pages one after another, in order, with their outlines and forms; encrypted as the
    first that was encrypted."""
    writer = PdfWriter()
    keep: Lock | None = None
    for path in paths:
        reader, needed = opened(path, password)
        keep = keep or needed
        with guarded(path.name):
            writer.append(reader)
    with guarded(paths[0].name if paths else "The PDF"):
        return written(writer, keep)


def extract(path: Path, spec: str = "", password: str = "") -> bytes:
    """A PDF of some of a PDF's pages (`pdfs.pages_in`), in the order given, a page given twice
    there twice: pages taken out, reordered or repeated."""
    reader, keep = opened(path, password)
    with guarded(path.name):
        chosen = pages_in(spec, len(reader.pages), path.name)
        writer = PdfWriter()
        writer.append(reader, pages=[n - 1 for n in chosen])
        return written(writer, keep)


def split(path: Path, every: int = 1, password: str = "") -> list[tuple[int, int, bytes]]:
    """A PDF cut into PDFs of `every` pages, the last of what's left: each part's first and last
    page, from 1, and its bytes."""
    if every < 1:
        raise PdfError("Pages Per File is 1 or more, not {every}", every=every)
    reader, keep = opened(path, password)
    parts = []
    with guarded(path.name):
        count = len(reader.pages)
        for first in range(0, count, every):
            last = min(first + every, count)
            writer = PdfWriter()
            writer.append(reader, pages=list(range(first, last)))
            parts.append((first + 1, last, written(writer, keep)))
    return parts


def rotate(path: Path, angle: int, spec: str = "", password: str = "") -> bytes:
    """A PDF with some of its pages (`pdfs.pages_in`, each once) turned clockwise by `angle`, 90,
    180 or 270 degrees; the rest as they were."""
    if angle % 360 not in ANGLES:
        raise PdfError("Pages turn by 90, 180 or 270 degrees, not {angle}", angle=angle)
    reader, keep = opened(path, password)
    with guarded(path.name):
        writer = PdfWriter(clone_from=reader)
        for number in dict.fromkeys(pages_in(spec, len(writer.pages), path.name)):
            writer.pages[number - 1].rotate(angle % 360)
        return written(writer, keep)


def _pdf_date(value: Any, field: str) -> str:
    """An ISO 8601 date or time as PDF writes one, D:20240301093000-05'00'."""
    try:
        when = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        try:
            when = datetime.combine(date.fromisoformat(str(value).strip()), datetime.min.time())
        except ValueError:
            raise PdfError(
                "{field} is a date, as 2024-03-01 or 2024-03-01T09:30:00, not {value}",
                field=field,
                value=repr(value),
            ) from None
    text = when.strftime("D:%Y%m%d%H%M%S")
    offset = when.utcoffset()
    if offset is None:
        return text
    minutes = int(offset.total_seconds() // 60)
    sign = "-" if minutes < 0 else "+"
    return text + f"{sign}{abs(minutes) // 60:02d}'{abs(minutes) % 60:02d}'"


def set_metadata(path: Path, changes: dict[str, Any], password: str = "") -> bytes:
    """A PDF with metadata fields (`pdfs.METADATA`'s keys) set, an empty or null one removed and
    the rest kept; dates are ISO 8601."""
    unknown = [key for key in changes if key not in METADATA]
    if unknown:
        raise PdfError(
            "A PDF has no metadata field {field}: its fields are {fields}",
            field=unknown[0],
            fields=", ".join(METADATA),
        )
    reader, keep = opened(path, password)
    with guarded(path.name):
        writer = PdfWriter(clone_from=reader)
        info = {str(k): v for k, v in (writer.metadata or {}).items()}
        for key, value in changes.items():
            name = "/" + METADATA[key]
            if value is None or str(value).strip() == "":
                info.pop(name, None)
            elif isinstance(value, list):
                info[name] = ", ".join(str(v) for v in value)
            else:
                info[name] = _pdf_date(value, key) if key in _DATES else str(value)
        writer.metadata = info
        return written(writer, keep)


def encrypt(
    path: Path,
    new_password: str = "",
    owner_password: str = "",
    allow: tuple[str, ...] = tuple(_PERMISSIONS),
    password: str = "",
) -> bytes:
    """A PDF encrypted with AES-256: `new_password` opens it, with only the rights `allow` names
    (printing, copying, changes), and `owner_password` with every right. Without an owner
    password one is made up when a right is taken away, so it can't be given back by opening it
    with `new_password`. With neither password, it's written unencrypted: its password taken
    off."""
    reader, _ = opened(path, password)
    rights = -1
    for key, flags in _PERMISSIONS.items():
        if key not in allow:
            rights &= ~flags
    if rights != -1 and not owner_password:
        owner_password = secrets.token_urlsafe(24)
    with guarded(path.name):
        writer = PdfWriter(clone_from=reader)
        return encrypted(writer, new_password, owner_password, rights)
