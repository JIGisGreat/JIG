"""How big text brought in is, as the limits on contacts and calendars count it and say it
(docs/communication/contacts.md#address-books, docs/communication/calendar/syncing.md#limits): its
size in bytes, a size as a message shows it, and how many items a vCard or iCalendar file
holds, counted before it's read."""

from __future__ import annotations

import math
import re


def size(text: str) -> int:
    """Bytes `text` takes as UTF-8."""
    return len(text) if text.isascii() else len(text.encode())


def megabytes(n: int) -> str:
    """A size in MB as a message shows it, rounded up to a tenth, so one just past a limit
    doesn't show as it: 8, 256.1."""
    return f"{math.ceil(n * 10 / 1048576) / 10:g}"


def counted(text: str, component: str) -> int:
    """How many `component`s (VCARD, VEVENT) `text` begins, counted before it's read."""
    pattern = rf"^BEGIN:[ \t]*{component}[ \t]*\r?$"
    return len(re.findall(pattern, text, re.I | re.M))
