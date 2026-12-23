"""Which statements of SurrealQL change records, to say so when read-only Query ran them
(docs/architecture/database/server.md#connection-and-roles).

The database is what refuses them: a viewer's CREATE, UPDATE, UPSERT, DELETE, INSERT or RELATE
changes nothing and answers as though it had, with no records. This only reads which statement is
which, so Query can say it refused one rather than that it worked; it never decides what runs."""

from __future__ import annotations

# What a statement that changes records starts with.
_CHANGES = frozenset({"CREATE", "UPDATE", "UPSERT", "DELETE", "INSERT", "RELATE"})
_OPEN = {"(": ")", "[": "]", "{": "}"}
_QUOTES = {"'": "'", '"': '"', "`": "`", "⟨": "⟩"}


def _skip_quoted(text: str, i: int) -> int:
    """Past the quoted text starting at `i`, a backslash escaping the next character."""
    end = _QUOTES[text[i]]
    i += 1
    while i < len(text) and text[i] != end:
        i += 2 if text[i] == "\\" else 1
    return i + 1


def _skip_comment(text: str, i: int) -> int | None:
    """Past the comment starting at `i`, or None when there's none there."""
    two = text[i : i + 2]
    if two in ("--", "//") or text[i] == "#":
        end = text.find("\n", i)
        return len(text) if end < 0 else end + 1
    if two == "/*":
        end = text.find("*/", i + 2)
        return len(text) if end < 0 else end + 2
    return None


def statements(text: str) -> list[str]:
    """The text's top-level statements, split at semicolons outside quotes, comments and
    brackets, each with its comments left out and stripped; empty ones aren't counted."""
    out: list[str] = []
    current: list[str] = []
    depth: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in _QUOTES:
            j = _skip_quoted(text, i)
            current.append(text[i:j])
            i = j
            continue
        if (j := _skip_comment(text, i)) is not None:
            current.append(" ")
            i = j
            continue
        if ch in _OPEN:
            depth.append(_OPEN[ch])
        elif depth and ch == depth[-1]:
            depth.pop()
        elif ch == ";" and not depth:
            out.append("".join(current).strip())
            current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    out.append("".join(current).strip())
    return [s for s in out if s]


def changes_records(statement: str) -> bool:
    """Whether a statement is one that creates, changes or deletes records."""
    word = statement.split(None, 1)[0].upper() if statement.split() else ""
    return word in _CHANGES
