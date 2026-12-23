"""A chat's title as it's kept: one line of plain words (docs/ai/agents/chats.md).

A title is shown on one line in the Chats list and the Chat editor's header, where Markdown isn't
drawn, and the model that names a chat often answers with it anyway: `**Garden Plan**`,
`"Garden Plan"`, `# Garden Plan`, or a title and a line more. So a title loses its newlines, its
Markdown marks and the quotes around it, whoever sets it. A title JIG suggests (Name Chat's, or a
chat's first message) also loses a list item's or a quote's mark at its start and a `Title:`
before it; a person's own keeps them, as `2. Garden` may be what they meant."""

from __future__ import annotations

import re

from ..names import clean_name

# Emphasis and code marks: `**`, `__`, `*`, `_` at a word's edge, and backticks.
_EMPHASIS = re.compile(r"\*\*|__|`+|(?<!\w)[*_]|[*_](?!\w)")
# A heading's mark at the start.
_HEADING = re.compile(r"^\s*#{1,6}\s+")
# A quote's mark or a list item's at the start, and a model's `Title:`, for a suggested title.
_LEADING = re.compile(r"^\s*(?:>|[-+*]|\d+[.)])\s+")
_LABEL = re.compile(r"^\s*(?:chat\s+)?title\s*:\s*", re.IGNORECASE)
# A link's words kept, its address dropped: [words](address).
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
# Quotes around the whole title, straight or curly.
_QUOTES = ('""', "''", "“”", "‘’", "«»")


def chat_title(text: str, suggested: bool = False) -> str:
    """`text` as a chat's title: on one line, without Markdown's marks or the quotes around it,
    then cleaned as every name is (`clean_name`). Empty when nothing's left. A `suggested` one,
    JIG's rather than a person's, loses a list's or a quote's mark and a `Title:` too."""
    line = " ".join(text.split())
    line = _LINK.sub(r"\1", line)
    line = _HEADING.sub("", line)
    if suggested:
        line = _LEADING.sub("", line)
    line = _EMPHASIS.sub("", line)
    line = " ".join(line.split())
    if suggested:
        line = _LABEL.sub("", line)
    while len(line) >= 2 and any(line[0] == a and line[-1] == b for a, b in _QUOTES):
        line = line[1:-1].strip()
    if suggested:
        line = _LABEL.sub("", line)
    return clean_name(line)
