"""Messages' bodies (docs/communication/mail/servers-and-syncing.md#messages): fetched when a
message is opened and kept in `cache/mail/`, a file each named by its id, up to `LIMIT` with the
least lately read going first; and read with Python's `email`: the text, the HTML, and the
attachments."""

from __future__ import annotations

import os
import re
from email import message_from_bytes, policy
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# How much the cache keeps, in bytes.
LIMIT = 500 * 1024 * 1024
# A message's text as Get Message and search give it, in characters.
TEXT_KEPT = 200_000
# What search keeps of each body fetched.
SEARCHED = 20_000

BLOCKS = {"p", "div", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre"}
HIDDEN = {"script", "style", "head", "title"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden += 1
        elif tag in BLOCKS:
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n• ")

    def handle_endtag(self, tag: str) -> None:
        if tag in HIDDEN:
            self.hidden = max(0, self.hidden - 1)
        elif tag in BLOCKS:
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.out.append(re.sub(r"\s+", " ", data))


def text_of_html(markup: str) -> str:
    """Text made from HTML: its words, a line for each block, scripts and styles left out."""
    p = _Text()
    p.feed(markup)
    p.close()
    lines = [line.strip() for line in "".join(p.out).splitlines()]
    # The parser has turned character references into characters already.
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _content(part: EmailMessage) -> str:
    try:
        got = part.get_content()
    except (LookupError, ValueError, AssertionError):  # an unknown charset or a broken part
        payload = part.get_payload(decode=True)
        got = payload.decode("utf-8", "replace") if isinstance(payload, bytes) else ""
    return got if isinstance(got, str) else ""


def read(raw: bytes) -> dict[str, Any]:
    """A message's text (its text/plain part, else text made from its HTML), its HTML when it
    has some, its attachments' names, types, sizes and content ids, and every header as it
    came, unfolded."""
    m = message_from_bytes(raw, policy=policy.default)
    assert isinstance(m, EmailMessage)
    plain = m.get_body(preferencelist=("plain",))
    rich = m.get_body(preferencelist=("html",))
    markup = _content(rich) if isinstance(rich, EmailMessage) else ""
    words = _content(plain) if isinstance(plain, EmailMessage) else ""
    if not words.strip() and markup:
        words = text_of_html(markup)
    # Lines end as Python's do, whatever the message's ends were (SMTP's CRLF).
    words = words.replace("\r\n", "\n")
    files = []
    for part in m.iter_attachments():
        if not isinstance(part, EmailMessage):
            continue
        payload = part.get_payload(decode=True)
        files.append(
            {
                "name": part.get_filename() or "attachment",
                "type": part.get_content_type(),
                "size": len(payload) if isinstance(payload, bytes) else 0,
                "cid": str(part.get("Content-ID", "") or "").strip("<> "),
            }
        )
    headers = [
        {"name": k, "value": re.sub(r"\r?\n[ \t]+", " ", str(v)).strip()} for k, v in m.raw_items()
    ]
    return {"text": words[:TEXT_KEPT], "html": markup, "attachments": files, "headers": headers}


def attached(raw: bytes) -> list[tuple[str, bytes]]:
    """A message's attachments: each one's name, as `read` gives it, and its bytes."""
    m = message_from_bytes(raw, policy=policy.default)
    assert isinstance(m, EmailMessage)
    out = []
    for part in m.iter_attachments():
        if isinstance(part, EmailMessage):
            payload = part.get_payload(decode=True)
            data = payload if isinstance(payload, bytes) else b""
            out.append((part.get_filename() or "attachment", data))
    return out


class Bodies:
    def __init__(self, folder: Path, limit: int = LIMIT):
        self.folder = folder
        self.limit = limit

    def _path(self, ref: str) -> Path:
        return self.folder / f"{re.sub(r'[^A-Za-z0-9_-]', '_', ref)}.eml"

    def get(self, ref: str) -> bytes | None:
        """A body kept, marked as read now; None when it isn't kept."""
        path = self._path(ref)
        try:
            raw = path.read_bytes()
            os.utime(path)
        except OSError:
            return None
        return raw

    def put(self, ref: str, raw: bytes) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self._path(ref).write_bytes(raw)
        self.sweep()

    def sweep(self) -> None:
        """The least lately read go until what's kept fits."""
        try:
            files = [(p, p.stat()) for p in self.folder.glob("*.eml")]
        except OSError:
            return
        total = sum(s.st_size for _, s in files)
        for p, s in sorted(files, key=lambda x: x[1].st_mtime):
            if total <= self.limit:
                break
            p.unlink(missing_ok=True)
            total -= s.st_size

    def drop(self, refs: list[str]) -> None:
        for ref in refs:
            self._path(ref).unlink(missing_ok=True)

    def clear(self) -> None:
        if self.folder.is_dir():
            for p in self.folder.glob("*.eml"):
                p.unlink(missing_ok=True)
