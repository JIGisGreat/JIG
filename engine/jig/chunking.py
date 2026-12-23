"""Splitting a text into chunks for embedding: Split into Chunks, and chats as they're embedded
(docs/ai/context.md#search-by-meaning)."""

from __future__ import annotations

import re

# As Count Tokens estimates, about four characters a token
# (docs/ai/models/replies-and-embeddings.md#context-length).
CHARS_PER_TOKEN = 4

# Where a text may be cut, coarsest first: after a blank line, a line, a sentence, a word. Each
# matches the separator a piece ends with, so the pieces joined are the text.
BOUNDARIES = (
    re.compile(r"\n[ \t]*\n\s*"),
    re.compile(r"\n\s*"),
    re.compile(r"[.!?…]+[\"'”’)\]]*\s+"),
    re.compile(r"\s+"),
)


def split_chunks(text: str, size: int, overlap: int) -> list[str]:
    """Text cut into chunks of at most Size tokens, at paragraphs where it can, then lines,
    sentences and words (characters for a word longer than a chunk). Each after the first starts
    with up to Overlap tokens of the one before, from the coarsest boundary in that much, so a
    sentence cut between two is whole in one. Overlap is held to half the Size."""
    most = max(size, 1) * CHARS_PER_TOKEN
    over = min(max(overlap, 0) * CHARS_PER_TOKEN, most // 2)
    chunks, current = [], ""
    for piece in _pieces(text, most - over):
        if current and len(current) + len(piece) > most - over:
            chunks.append(current)
            current = ""
        current += piece
    if current:
        chunks.append(current)
    out = [c.strip() for c in chunks[:1]]
    pairs = zip(chunks, chunks[1:], strict=False)
    out += [(_tail(before, over) + c).strip() for before, c in pairs]
    return [c for c in out if c]


def _cut(text: str, boundary: re.Pattern[str]) -> list[str]:
    ends = [m.end() for m in boundary.finditer(text) if 0 < m.end() < len(text)]
    return [text[a:b] for a, b in zip([0, *ends], [*ends, len(text)], strict=True)]


def _pieces(text: str, most: int) -> list[str]:
    """The text cut, coarsest first, into pieces of at most `most` characters."""
    out: list[str] = []
    stack = [(text, 0)]
    while stack:
        piece, level = stack.pop()
        if len(piece) <= most:
            out.append(piece)
        elif level == len(BOUNDARIES):
            out += [piece[i : i + most] for i in range(0, len(piece), most)]
        else:
            stack += [(p, level + 1) for p in reversed(_cut(piece, BOUNDARIES[level]))]
    return out


def _tail(text: str, most: int) -> str:
    """The end of a chunk carried into the next: the longest of at most `most` characters starting
    at the coarsest boundary there is. With none, nothing, rather than part of a word, unless the
    chunk is one word cut between characters."""
    if not most:
        return ""
    start = len(text) - most
    for boundary in BOUNDARIES:
        ends = [m.end() for m in boundary.finditer(text) if start <= m.end() < len(text)]
        if ends:
            return text[ends[0] :]
    return "" if BOUNDARIES[-1].search(text) else text[max(start, 0) :]
