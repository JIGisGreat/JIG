"""Record ids and values between SurrealDB and JSON: plain values out, tagged ones in, and
SurrealQL literals."""

from __future__ import annotations

import base64
import json
import math
import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from .names import _IDENT, _INT, DatabaseError, _ident, table_name

# ── Record ids ─────────────────────────────────────────────────────────────────


def _rid_class() -> Any:
    from surrealdb import RecordID

    return RecordID


def format_id(rid: Any, literal: bool = False) -> str:
    """`table:key` as SurrealDB 3 writes it: `note:a`, `note:1`, `` note:`a b` ``, `note:[1, 2]`.
    As a literal in a statement, names are quoted (`` `update`:`a` ``), since a SurrealQL word
    doesn't parse bare."""
    key = rid.id
    table = _ident(rid.table_name) if literal else _shown(rid.table_name)
    if isinstance(key, bool) or not isinstance(key, (int, str)):
        return f"{table}:{surql(key)}"
    if isinstance(key, int):
        return f"{table}:{key}"
    # As SurrealDB writes them: letters, digits and underscores with at least one letter.
    simple = re.match(r"^[A-Za-z0-9_]+$", key) and re.search(r"[A-Za-z]", key)
    return f"{table}:{key if simple and not literal else _ident(key)}"


def _shown(name: str) -> str:
    return name if _IDENT.match(name) else _ident(name)


def _unescape(text: str) -> tuple[str, str]:
    """Read a ⟨…⟩ or `…` name at the start of `text`; returns it and the rest."""
    close = "⟩" if text[0] == "⟨" else "`"
    out, i = [], 1
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            out.append(text[i + 1])
            i += 2
            continue
        if ch == close:
            return "".join(out), text[i + 1 :]
        out.append(ch)
        i += 1
    raise DatabaseError("unclosed {text} in a record id", text=text[0])


def parse_id(text: Any) -> Any:
    """A `table:key` string as a record id. Keys: a number, a name, `` `any text` `` (or
    `⟨any text⟩`, as SurrealDB 2 wrote it), or a JSON array or object."""
    rid_class = _rid_class()
    if isinstance(text, rid_class):
        return text
    text = str(text or "").strip()
    if not text:
        raise DatabaseError("no record id given")
    if text[0] in "⟨`":
        table, rest = _unescape(text)
    else:
        table, sep, rest = text.partition(":")
        if not sep:
            raise DatabaseError("{text} isn't a record id: it should be table:key", text=repr(text))
        rest = ":" + rest
    if not rest.startswith(":") or len(rest) < 2:
        raise DatabaseError("{text} isn't a record id: it should be table:key", text=repr(text))
    table = table_name(table) if text[0] not in "⟨`" else table
    key_text = rest[1:]
    key: Any
    if key_text[0] in "⟨`":
        key, tail = _unescape(key_text)
        if tail:
            raise DatabaseError("{text} isn't a record id", text=repr(text))
    elif _INT.match(key_text):
        key = int(key_text)
    elif key_text[0] in "[{":
        try:
            key = json.loads(key_text)
        except ValueError as e:
            raise DatabaseError(
                "{text}: write array and object keys as JSON, with quoted names", text=repr(text)
            ) from e
    else:
        key = key_text
    return rid_class(table, key)


# ── Values ─────────────────────────────────────────────────────────────────────


def _kind(v: Any) -> str | None:
    """The SurrealDB type of a value that JSON can't hold, or None."""
    from surrealdb import Duration, RecordID, Table
    from surrealdb.data.types.geometry import Geometry, GeometryCollection

    if isinstance(v, RecordID):
        return "link"
    if isinstance(v, datetime):
        return "datetime"
    if isinstance(v, uuid.UUID):
        return "uuid"
    if isinstance(v, Duration):
        return "duration"
    if isinstance(v, Decimal):
        return "decimal"
    if isinstance(v, (bytes, bytearray)):
        return "bytes"
    if isinstance(v, (Geometry, GeometryCollection)):
        return "geometry"
    if isinstance(v, Table):
        return "table"
    return None


def _geojson(g: Any) -> dict[str, Any]:
    from surrealdb.data.types.geometry import GeometryCollection

    if isinstance(g, GeometryCollection):
        return {"type": "GeometryCollection", "geometries": [_geojson(x) for x in g.geometries]}
    kind = type(g).__name__.removeprefix("Geometry")
    kind = {"Line": "LineString", "MultiLine": "MultiLineString"}.get(kind, kind)
    return {"type": kind, "coordinates": json.loads(json.dumps(g.get_coordinates()))}


def _is_null(v: Any) -> bool:
    """NULL, a field that holds null; None is NONE, no value at all. JSON has only null."""
    from surrealdb import Null

    return v is Null


def _is_set(v: Any) -> bool:
    """A set, which JSON gives as a list."""
    from surrealdb import SurrealSet

    return isinstance(v, SurrealSet)


# Values JSON holds as they are.
_AS_IS = frozenset((str, int, bool))


def plain(v: Any) -> Any:
    """A database value as JSON: NULL as null, as NONE is, and a set as a list."""
    if v is None or type(v) in _AS_IS:  # most of a listing's values, quickly (H194)
        return v
    if _is_null(v):
        return None
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [plain(x) for x in v]
    kind = _kind(v)
    if kind is None:
        if isinstance(v, float) and not math.isfinite(v):
            return None
        return v
    if kind == "link":
        return format_id(v)
    if kind == "datetime":
        return _iso(v)
    if kind == "duration":
        return v.to_string()
    if kind == "decimal":
        return str(v)
    if kind == "bytes":
        return base64.b64encode(bytes(v)).decode()
    if kind == "geometry":
        return _geojson(v)
    return str(v)


def _iso(d: datetime) -> str:
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.astimezone(UTC).isoformat().replace("+00:00", "Z")


def kinds(record: dict[str, Any]) -> dict[str, str]:
    """Which top-level fields hold a type JSON can't, so the editor can show a link as a link
    and a date as a date, and write them back tagged."""
    out = {}
    for k, v in record.items():
        if (kind := _kind(v)) is not None:
            out[str(k)] = kind
    return out


TAGS = ("$link", "$datetime", "$uuid", "$duration", "$decimal", "$bytes")


def typed(v: Any) -> Any:
    """JSON from the API or a node as database values: tagged values become their types."""
    if isinstance(v, dict):
        if len(v) == 1:
            ((tag, inner),) = v.items()
            if tag in TAGS:
                return _untag(tag, inner)
        return {k: typed(x) for k, x in v.items()}
    if isinstance(v, list):
        return [typed(x) for x in v]
    return v


def _untag(tag: str, value: Any) -> Any:
    from surrealdb import Duration

    try:
        if tag == "$link":
            return parse_id(value)
        if tag == "$datetime":
            d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=UTC)
        if tag == "$uuid":
            return uuid.UUID(str(value))
        if tag == "$duration":
            return Duration.parse(str(value))
        if tag == "$decimal":
            return Decimal(str(value))
        return base64.b64decode(str(value))
    except DatabaseError:
        raise
    except Exception as e:
        raise DatabaseError("{value} isn't a valid {tag}", value=repr(value), tag=tag[1:]) from e


def keep_types(new: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Fields written back with the plain form of what they hold keep their type, so a record
    read, edited and written back doesn't turn its links and dates into strings, its sets into
    arrays, or its NULLs into NONE (which removes the field)."""
    out = {}
    for k, v in new.items():
        old = current.get(k)
        out[k] = old if old is not None and _kind_anywhere(old) and plain(old) == v else typed(v)
    return out


def _kind_anywhere(v: Any) -> bool:
    stack = [v]
    while stack:
        x = stack.pop()
        if _is_null(x) or _is_set(x):
            return True
        if isinstance(x, dict):
            stack.extend(x.values())
        elif isinstance(x, (list, tuple)):
            stack.extend(x)
        elif _kind(x) is not None:
            return True
    return False


def surql(v: Any) -> str:
    """A value as a SurrealQL literal, for exports."""
    if v is None:
        return "NONE"
    if _is_null(v):
        return "NULL"
    if _is_set(v):
        return "<set>[" + ", ".join(surql(x) for x in v) + "]"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "math::nan"
        if math.isinf(v):
            return "math::inf" if v > 0 else "-math::inf"
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{json.dumps(str(k))}: {surql(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple, set)):
        return "[" + ", ".join(surql(x) for x in v) + "]"
    kind = _kind(v)
    if kind == "link":
        return format_id(v, literal=True)
    if kind == "datetime":
        return f'd"{_iso(v)}"'
    if kind == "uuid":
        return f'u"{v}"'
    if kind == "duration":
        return v.to_string()
    if kind == "decimal":
        return f"{v}dec"
    if kind == "bytes":
        return f'encoding::base64::decode("{base64.b64encode(bytes(v)).decode()}")'
    if kind == "geometry":
        return surql(_geojson(v))
    if kind == "table":
        return f"type::table({json.dumps(str(v))})"
    return json.dumps(str(v))
