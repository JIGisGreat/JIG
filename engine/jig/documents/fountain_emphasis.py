"""A Fountain line's emphasis (docs/editors/text-editor/fountain.md): `*italic*`, `**bold**`,
`***both***` and `_underline_`, nested, a mark opening before text and closing after it, never
across lines; `\\` escapes a mark, and an underscore inside a word is text, as Markdown has it.

Where each mark could close is found once, so a long line of marks that never close is read in
one pass rather than searched from each."""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field

# A run of text and its styles: "" or some of "b", "i" and "u", in that order.
Span = tuple[str, str]
Line = list[Span]

STYLES = {("*", 1): "i", ("*", 2): "b", ("*", 3): "bi", ("_", 1): "u"}


@dataclass
class _Marks:
    runs: dict[int, int] = field(default_factory=dict)  # each run of marks' start and length
    escaped: set[int] = field(default_factory=set)  # each `\` that escapes the next character
    closing: dict[tuple[str, int], list[int]] = field(default_factory=dict)  # where each can close


def spans(text: str) -> Line:
    out: list[Span] = []
    _read(text, 0, len(text), "", out, _marks(text))
    merged: list[Span] = []
    for run, style in out:
        if not run:
            continue
        if merged and merged[-1][1] == style:
            merged[-1] = (merged[-1][0] + run, style)
        else:
            merged.append((run, style))
    return merged


def _marks(s: str) -> _Marks:
    m = _Marks()
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in "*_\\":
            m.escaped.add(i)
            i += 2
        elif c in "*_":
            n = 1
            while i + n < len(s) and s[i + n] == c:
                n += 1
            m.runs[i] = n
            word = c == "_" and i + n < len(s) and s[i + n].isalnum()
            if i > 0 and not s[i - 1].isspace() and not word:
                m.closing.setdefault((c, n), []).append(i)
            i += n
        else:
            i += 1
    return m


def _read(s: str, lo: int, hi: int, style: str, out: list[Span], m: _Marks) -> None:
    """`s[lo:hi]` in `style`; nested at most three deep, as a mark already open is text."""
    buf: list[str] = []
    i = lo
    while i < hi:
        if i in m.escaped:
            buf.append(s[i + 1])
            i += 2
            continue
        n = m.runs.get(i)
        if n is None:
            buf.append(s[i])
            i += 1
            continue
        c = s[i]
        adds = STYLES.get((c, n), "")
        opens = (
            adds
            and not set(adds) <= set(style)
            and i + n < hi
            and not s[i + n].isspace()
            and not (c == "_" and i > 0 and s[i - 1].isalnum())  # snake_case
        )
        close = _next(m.closing.get((c, n), []), i + n, hi) if opens else -1
        if close < 0:
            buf.append(s[i : i + n])
            i += n
            continue
        out.append(("".join(buf), style))
        buf = []
        _read(s, i + n, close, "".join(sorted(set(style) | set(adds))), out, m)
        i = close + n
    out.append(("".join(buf), style))


def _next(places: list[int], lo: int, hi: int) -> int:
    """The first of `places` from `lo` and before `hi`, or -1."""
    k = bisect_left(places, lo)
    return places[k] if k < len(places) and places[k] < hi else -1
