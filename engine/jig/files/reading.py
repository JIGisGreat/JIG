"""Reading files: encodings, text and bytes, and hashes (docs/editors/text-editor/README.md)."""

from __future__ import annotations

import codecs
import hashlib
import mimetypes
from pathlib import Path
from typing import Any, NamedTuple

from ..messages import Message, Said, msg


class NotText(Said, ValueError):
    """The file isn't text, or isn't text in the encoding asked for."""


class NotEncodable(Said, ValueError):
    """The text has a character the encoding it's saved in doesn't have."""


# How much of a file is read to decide whether it's text.
SNIFF_BYTES = 8192


class Encoding(NamedTuple):
    id: str
    label: str
    codec: str
    bom: bytes = b""


# The encodings texts are read and saved in (docs/editors/text-editor/files.md#encodings), as the
# Reopen and Save with Encoding menus and the file nodes list them. UTF-16 is written with its
# byte-order mark, as it nearly always has one.
ENCODINGS: tuple[Encoding, ...] = (
    Encoding("utf-8", "UTF-8", "utf-8"),
    Encoding("utf-8-bom", msg("UTF-8 with BOM"), "utf-8", codecs.BOM_UTF8),
    Encoding("utf-16le", "UTF-16 LE", "utf-16-le", codecs.BOM_UTF16_LE),
    Encoding("utf-16be", "UTF-16 BE", "utf-16-be", codecs.BOM_UTF16_BE),
    Encoding("windows-1252", msg("Western (Windows-1252)"), "cp1252"),
    Encoding("iso-8859-1", msg("Western (ISO-8859-1)"), "latin-1"),
    Encoding("iso-8859-15", msg("Western (ISO-8859-15)"), "iso8859-15"),
    Encoding("mac-roman", msg("Western (Mac Roman)"), "mac-roman"),
    Encoding("ibm-437", msg("DOS (IBM 437)"), "cp437"),
    Encoding("windows-1250", msg("Central European (Windows-1250)"), "cp1250"),
    Encoding("iso-8859-2", msg("Central European (ISO-8859-2)"), "iso8859-2"),
    Encoding("windows-1251", msg("Cyrillic (Windows-1251)"), "cp1251"),
    Encoding("koi8-r", msg("Cyrillic (KOI8-R)"), "koi8-r"),
    Encoding("koi8-u", msg("Cyrillic (KOI8-U)"), "koi8-u"),
    Encoding("windows-1253", msg("Greek (Windows-1253)"), "cp1253"),
    Encoding("iso-8859-7", msg("Greek (ISO-8859-7)"), "iso8859-7"),
    Encoding("windows-1254", msg("Turkish (Windows-1254)"), "cp1254"),
    Encoding("windows-1255", msg("Hebrew (Windows-1255)"), "cp1255"),
    Encoding("windows-1256", msg("Arabic (Windows-1256)"), "cp1256"),
    Encoding("windows-1257", msg("Baltic (Windows-1257)"), "cp1257"),
    Encoding("windows-1258", msg("Vietnamese (Windows-1258)"), "cp1258"),
    Encoding("windows-874", msg("Thai (Windows-874)"), "cp874"),
    Encoding("shift-jis", msg("Japanese (Shift JIS)"), "cp932"),
    Encoding("euc-jp", msg("Japanese (EUC-JP)"), "euc-jp"),
    Encoding("gb18030", msg("Simplified Chinese (GB 18030)"), "gb18030"),
    Encoding("big5", msg("Traditional Chinese (Big5)"), "big5"),
    Encoding("euc-kr", msg("Korean (EUC-KR)"), "cp949"),
)
_ENCODINGS = {e.id: e for e in ENCODINGS}
# Detected only by their byte-order marks, longest first.
_BOMS = [e for e in ENCODINGS if e.bom]
# What a text that isn't UTF-8 is read as: Latin code pages can't be told apart by their bytes,
# so the most common one, and ISO-8859-1 for the five bytes Windows-1252 leaves undefined.
FALLBACKS = ("windows-1252", "iso-8859-1")


class Decoded(NamedTuple):
    text: str
    encoding: str


def _encoding(id: str) -> Encoding:
    if id not in _ENCODINGS:
        raise ValueError(f"Unknown encoding “{id}”: use one of {', '.join(_ENCODINGS)}")
    return _ENCODINGS[id]


def read_text(path: Path, encoding: str = "auto") -> Decoded:
    """A text file's contents and encoding. Line endings are kept, and a byte-order mark isn't
    part of the text."""
    if path.is_dir():
        raise IsADirectoryError(f"{path} is a folder, not a file")
    return decode(path.read_bytes(), encoding, path.name, _kind(path))


def decode(data: bytes, encoding: str = "auto", name: str = "", mime: str = "") -> Decoded:
    """Bytes as text in `encoding`, or, for `auto`, detected
    (docs/editors/text-editor/files.md#encodings): a byte-order mark gives UTF-8 or UTF-16, then
    valid UTF-8 is UTF-8, and anything else is read as Windows-1252. A NUL byte near the start means
    it isn't text: the file `name`'s, of the `mime` type its name says."""
    if encoding != "auto":
        e = _encoding(encoding)
        body = data[len(e.bom) :] if e.bom and data.startswith(e.bom) else data
        try:
            return Decoded(body.decode(e.codec), e.id)
        except UnicodeDecodeError as err:
            raise _not_text(name, mime, Message(e.label)) from err
    for e in _BOMS:
        if data.startswith(e.bom):
            try:
                return Decoded(data[len(e.bom) :].decode(e.codec), e.id)
            except UnicodeDecodeError:
                break
    if b"\0" in data[:SNIFF_BYTES]:
        raise _not_text(name, mime)
    for id in ("utf-8", *FALLBACKS):
        try:
            return Decoded(data.decode(_ENCODINGS[id].codec), id)
        except UnicodeDecodeError:
            continue
    raise _not_text(name, mime)  # unreachable: ISO-8859-1 decodes every byte


def _not_text(name: str, mime: str, label: Message | None = None) -> NotText:
    """Why it isn't text, in `label`'s encoding or any, each its own sentence."""
    if label is None:
        if not name:
            return NotText("The file isn't text")
        if mime:
            return NotText("{name} isn't text (it looks like {mime})", name=name, mime=mime)
        return NotText("{name} isn't text", name=name)
    if not name:
        return NotText("The file isn't {label} text", label=label)
    if mime:
        return NotText(
            "{name} isn't {label} text (it looks like {mime})", name=name, label=label, mime=mime
        )
    return NotText("{name} isn't {label} text", name=name, label=label)


def encode(text: str, encoding: str = "utf-8") -> bytes:
    """Text as bytes in `encoding`, with its byte-order mark. A character the encoding doesn't
    have is an error, saying which and where, rather than lost."""
    e = _encoding(encoding)
    try:
        return e.bom + text.encode(e.codec)
    except UnicodeEncodeError as err:
        line = text.count("\n", 0, err.start) + 1
        raise NotEncodable(
            "“{text}” on line {line} isn't in {label}: save it in another encoding, such as UTF-8",
            text=text[err.start],
            line=line,
            label=Message(e.label),
        ) from err


def _kind(path: Path) -> str:
    """The type a file's name says it is, when that isn't text."""
    mime = mimetypes.guess_type(path.name)[0]
    return mime if mime and not mime.startswith("text/") else ""


def read_bytes(path: Path) -> bytes:
    if path.is_dir():
        raise IsADirectoryError(f"{path} is a folder, not a file")
    return path.read_bytes()


# Hash algorithms offered by Hash Text and Hash File, SHA-256 first: what a published file's
# fingerprint is compared with (docs/library/sharing/signing.md#fingerprints).
HASHES = [
    ("sha256", "SHA-256"),
    ("sha512", "SHA-512"),
    ("sha1", "SHA-1"),
    ("md5", "MD5"),
    ("blake2b", "BLAKE2b"),
]


def hash_bytes(data: bytes, algorithm: str = "sha256") -> str:
    """The data's hash in hex."""
    return _hasher(algorithm, data).hexdigest()


def hash_file(path: Path, algorithm: str = "sha256") -> str:
    """A file's hash in hex, read a piece at a time so large files don't fill memory."""
    if path.is_dir():
        raise IsADirectoryError(f"{path} is a folder, not a file")
    h = _hasher(algorithm)
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _hasher(algorithm: str, data: bytes = b"") -> Any:
    if algorithm not in dict(HASHES):
        raise ValueError(
            f"Unknown hash algorithm “{algorithm}”: use one of {', '.join(dict(HASHES))}"
        )
    return hashlib.new(algorithm, data)


# How much of a file whose name says nothing of its type is read to tell whether it's text.
SNIFF = 1024


def mime_of(path: Path, name: str, has_extension: bool, sniff: bool = True) -> str:
    """The type a file's name says, or for an extension no table knows (`.surql`, `.zig`),
    `text/plain` when its start reads as UTF-8 with no NUL, so code files open as text. A file
    without an extension is left to the editor, which takes it as text (README, Makefile). A
    listing passes `sniff=False`, so a folder of unknown files isn't a thousand opens."""
    mime = mimetypes.guess_type(name)[0]
    if mime or not has_extension or not sniff:
        return mime or ""
    try:
        with path.open("rb") as f:
            start = f.read(SNIFF)
    except OSError:
        return ""
    if b"\0" in start:
        return ""
    try:
        codecs.getincrementaldecoder("utf-8")().decode(start, final=False)
    except UnicodeDecodeError:
        return ""
    return "text/plain"
