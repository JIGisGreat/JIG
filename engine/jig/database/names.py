"""The databases and roles, errors, and SurrealQL names."""

from __future__ import annotations

import re
from typing import Any

from ..messages import Said

NAMESPACE = "jig"
SYSTEM = "system"
USER = "user"
WRITER = "jig_writer"
READER = "jig_reader"

# The most records List Records returns at once.
MAX_LIMIT = 1000
# Records per INSERT in an export.
EXPORT_BATCH = 500

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_FIELD = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_INT = re.compile(r"^-?\d+$")
_PREFIX = "There was a problem with the database: "

COMPARISONS = {
    "=": "=",
    "!=": "!=",
    "<": "<",
    "<=": "<=",
    ">": ">",
    ">=": ">=",
    "contains": "CONTAINS",
    "not contains": "CONTAINSNOT",
}


class DatabaseError(Said, Exception):
    """A problem worth showing the user, with their message."""


class NotFoundError(DatabaseError):
    pass


class MissingTable(DatabaseError):
    """A table that was never made: SurrealDB 3 refuses to read, change or delete from one,
    where 2 found nothing there."""


# What it says of one.
_MISSING = re.compile(r"^The table '.*' does not exist$", re.S)


def failed(result: Any) -> DatabaseError:
    """A statement's error as raised: a missing table's as `MissingTable`."""
    text = message(Exception(result))
    return MissingTable(text) if _MISSING.match(text) else DatabaseError(text)


class Unavailable(DatabaseError):
    """The database can't be used: busy, unreachable or failing to open."""


def message(e: BaseException) -> str:
    text = str(e) or type(e).__name__
    return text.removeprefix(_PREFIX).strip()


# ── Names ──────────────────────────────────────────────────────────────────────


def table_name(name: Any) -> str:
    """A table name: letters, digits and underscores, not starting with a digit."""
    name = str(name or "").strip()
    if not _IDENT.match(name):
        raise DatabaseError(
            f"{name!r} isn't a table name: use letters, digits and underscores, "
            "starting with a letter"
            if name
            else "no table given"
        )
    return name


def field_path(path: Any) -> str:
    """A field, or a nested one (`author.name`), escaped for SurrealQL."""
    path = str(path or "").strip()
    if not _FIELD.match(path):
        raise DatabaseError("{path} isn't a field name", path=repr(path))
    return ".".join(_ident(part) for part in path.split("."))


def quoted(name: str) -> str:
    """A table name as SurrealQL takes it, quoted."""
    return _ident(name)


def _ident(name: str) -> str:
    """A name in a statement, always quoted: one that's a SurrealQL word (`update`, `select`)
    doesn't parse bare, and which words those are changes between versions. Quoted in backticks,
    as SurrealDB 3 writes names, since its `⟨…⟩` can't hold a `⟩`."""
    return "`" + name.replace("\\", "\\\\").replace("`", "\\`") + "`"
