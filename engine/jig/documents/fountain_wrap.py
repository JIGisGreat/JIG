"""A Fountain line wrapped to a width in characters, its emphasis kept (`fountain_pages`)."""

from __future__ import annotations

from .fountain_emphasis import Line


def wrap(line: Line, width: int) -> list[Line]:
    """Broken at spaces, a word longer than the width cut; spaces at a break dropped, and
    those leading the line kept (action's indents); a tab as four spaces, as action has it."""
    line = [(t.replace("\t", "    "), style) for t, style in line]
    text = "".join(t for t, _ in line)
    return [_slice(line, a, b) for a, b in _cuts(text, width)]


def _cuts(text: str, width: int) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    start, n = 0, len(text)
    lead = n - len(text.lstrip(" "))  # a break is never among the leading spaces
    while n - start > width:
        end = start + width
        space = text.rfind(" ", max(start, lead) + 1, end + 1)
        if space < 0:
            out.append((start, end))
            start = end
            continue
        out.append((start, _trimmed(text, start, space)))
        start = space
        while start < n and text[start] == " ":
            start += 1
    out.append((start, _trimmed(text, start, n)))
    return out


def _trimmed(text: str, start: int, end: int) -> int:
    while end > start and text[end - 1] == " ":
        end -= 1
    return end


def _slice(line: Line, a: int, b: int) -> Line:
    out: Line = []
    at = 0
    for t, style in line:
        lo, hi = max(a, at), min(b, at + len(t))
        if lo < hi:
            out.append((t[lo - at : hi - at], style))
        at += len(t)
    return out
