"""A fingerprint compared with the one a sender gave (docs/library/sharing/signing.md#fingerprints).

Checking 64 characters by eye is error prone, so the Import dialog and the Inspect Package node
take the one the sender published as people paste it: in any case, with spaces or line breaks,
with a `sha256:` prefix, or as `sha256sum` prints it (the hash, then the file's name). The answer
says only whether it's the same file: a match isn't a sign that the file is safe."""

from __future__ import annotations

import re
from typing import Literal

Answer = Literal["match", "different", "invalid"]

_HEX = re.compile(r"[0-9a-f]{64}")
_PREFIX = re.compile(r"^(?:sha-?256)\s*[:=]?\s*", re.IGNORECASE)


def pasted_fingerprint(text: str) -> str | None:
    """The SHA-256 in what was pasted, in lower case, or None if it isn't one."""
    text = _PREFIX.sub("", text.strip()).lower()
    # As `sha256sum` prints it: the hash, then the file's name.
    first = text.split(maxsplit=1)[0] if text else ""
    if _HEX.fullmatch(first):
        return first
    joined = "".join(text.split())
    return joined if _HEX.fullmatch(joined) else None


def compare_fingerprint(expected: str, fingerprint: str) -> Answer:
    """Whether a file's fingerprint is the one given: `match`, `different`, or `invalid` when
    what was given isn't a SHA-256."""
    given = pasted_fingerprint(expected)
    if given is None:
        return "invalid"
    return "match" if given == fingerprint.strip().lower() else "different"
