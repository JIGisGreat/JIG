"""What a backup's database may do (docs/library/sharing/importing.md#trust-at-import): its
`database.surql` is run as the writer of the user's database, so it's read first and refused unless
it's what JIG's export writes: `OPTION IMPORT`, then tables, fields, indexes, analyzers and params
defined, then records inserted. Never a function, an event, a user or an access (each acts
afterwards, on every change or sign-in), never a definition that replaces one (`OVERWRITE`), and a
field's value, check or default, a view and the like only on a table it defines itself
(`_ACTING`); and never a statement anywhere else: SurrealDB runs one in
a value too (`[1, DELETE notes]`, `IF true THEN DELETE notes END`, a block, a closure), so every
word that starts one is refused wherever it is, unless it's plainly a name (an object's key, a field
after a `.`, a param, a record's key as in `actions:create`), as are calls to the user's own `fn::`
functions and scripts (`function() { … }`). The tables are the ones it names, not the manifest's.

A check of the text, not a parse: it reads strings, comments, quoted names and regular expressions
as SurrealDB does, and where it's unsure it refuses, so a backup it can't read stops the import
rather than running.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator

from ..messages import msg
from .kinds import PackageError

# A run is what the check never needs to look inside, read as one token: strings, numbers, commas
# and spaces, most of a backup's records. A number's one `.` has a digit after it: `1..` is a range.
_STRING = r"'[^'\\]*(?:\\.[^'\\]*)*'" + "|" + r'"[^"\\]*(?:\\.[^"\\]*)*"'
_TOKEN = re.compile(
    rf"""
     (?P<space>\s+)
    |(?P<comment>(?:--|//|\#)[^\n]*|/\*.*?\*/)
    |(?P<run>(?:{_STRING}|-?[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9]+)?[A-Za-z0-9_]*|,|\s+)+)
    |(?P<name>`[^`\\]*(?:\\.[^`\\]*)*`|⟨[^⟩\\]*(?:\\.[^⟩\\]*)*⟩)
    |(?P<word>[A-Za-z_][A-Za-z0-9_]*)
    |(?P<colons>::)
    |(?P<punct>.)
    """,
    re.S | re.X,
)

# Words that start a statement, which may only start the ones allowed below. SELECT, RETURN,
# LET, IF and the like only read or compute, and are left alone, and so is OPTION, a type's word
# too (`option<string>`), which only `OPTION IMPORT` may start.
_STATEMENTS = frozenset(
    (
        *("ACCESS", "ALTER", "BEGIN", "CANCEL", "COMMIT", "CREATE", "DEFINE", "DELETE"),
        *("INSERT", "KILL", "LIVE", "REBUILD", "RELATE", "REMOVE", "SLEEP", "UPDATE"),
        *("UPSERT", "USE"),
    )
)
# What a table's permissions are for (`PERMISSIONS FOR select, create, update, delete …`).
_PERMISSIONS = frozenset(("SELECT", "CREATE", "UPDATE", "DELETE"))
# What follows a record's key (`actions:create,`): a statement always has something after it.
_AFTER_KEY = frozenset(",]})")
_DEFINES = {"TABLE", "FIELD", "INDEX", "ANALYZER", "PARAM"}
# What in a table's, a field's or an index's definition acts on every later write: a value
# worked out, checked or typed, a view, records dropped, refused or deleted with what they
# reference, and permissions with conditions. Allowed only on a table the backup defines itself.
ACTING = {
    "TABLE": frozenset(("AS", "DROP", "SCHEMAFULL", "PERMISSIONS")),
    "FIELD": frozenset(
        ("VALUE", "ASSERT", "DEFAULT", "COMPUTED", "TYPE", "READONLY", "REFERENCE", "PERMISSIONS")
    ),
    # A unique index refuses a duplicate; a vector index (HNSW, M-tree) refuses a vector of
    # another size. A plain, a count or a full-text index only keeps a record found.
    "INDEX": frozenset(("UNIQUE", "HNSW", "MTREE")),
}
# Permissions that hold no condition.
_PLAIN_PERMISSIONS = frozenset(("NONE", "FULL"))
_OPEN, _CLOSE = "([{", ")]}"
# A regular expression, `/…/`, its `/` escaped inside it as `\/`; and what in one would hide the
# rest from the check if it were read as code: a string's quote, a quoted name, a comment.
_REGEX = re.compile(r"/(?:[^/\\]|\\.)+/", re.S)
_HIDING = re.compile(r"['\"`⟨#]|--|//|/\*")
# What a value follows, so a `/` there starts a regular expression: an operator, an opening
# bracket, a comma, an object's `:`, a statement's end.
_BEFORE_VALUE = frozenset("([{,:;=+-*/<>!|&?~^%@")


class _Tok:
    __slots__ = ("end", "kind", "start", "text", "up")

    def __init__(self, kind: str, text: str, start: int, end: int):
        self.kind, self.text, self.start, self.end = kind, text, start, end
        # A word in capitals, a run without its spaces (`, ` is a comma), anything else as it is.
        self.up = text.upper() if kind == "word" else text.strip() if kind == "run" else text


def _tokens(text: str) -> Iterator[tuple[str, str, int, int]]:
    """Each token's kind, text, start and end, with a regular expression (`/[a-z]'/`) read as
    SurrealDB reads it: a `/` where a value starts begins one, and one after a value divides
    (`4 / 2`). After a word or a name the check can't tell which SurrealDB takes (`VALUE /x/` is
    one, `a /x/` divides), so it reads what follows as code, which holds whatever either reading
    runs, unless it would hide something there: a quote, a quoted name or a comment's start."""
    pos, prev = 0, None
    while pos < len(text):
        comment = text.startswith(("//", "/*"), pos)
        found = _REGEX.match(text, pos) if text[pos] == "/" and not comment else None
        if found is not None:
            where = _where(prev)
            if where == "value":
                yield "regex", found.group(), pos, found.end()
                prev, pos = ("regex", found.group()), found.end()
                continue
            if where == "either" and _HIDING.search(found.group(), 1, len(found.group()) - 1):
                raise _refused(
                    msg(
                        "its database can't be imported: a “/” that may start a regular "
                        "expression holding quotes or a comment"
                    )
                )
        m = _TOKEN.match(text, pos)
        assert m is not None  # `punct` takes any character
        kind = m.lastgroup or "punct"
        if kind not in ("space", "comment"):
            prev = (kind, m.group())
        yield kind, m.group(), pos, m.end()
        pos = m.end()


def _where(prev: tuple[str, str] | None) -> str:
    """Whether a `/` after `prev` starts a value (`value`), divides one (`divides`), or may do
    either (`either`), as SurrealDB's parser has it."""
    if prev is None:
        return "value"
    kind, text = prev
    if kind == "run":
        return "value" if text.rstrip().endswith(",") else "divides"
    if kind == "regex" or (kind == "punct" and text in _CLOSE):
        return "divides"
    if kind == "punct" and text in _BEFORE_VALUE:
        return "value"
    return "either"


def _statements(text: str) -> Iterator[list[_Tok]]:
    """The statements, each as its tokens without spaces and comments, split at a `;` outside
    brackets. Brackets that don't match are refused."""
    toks: list[_Tok] = []
    depth: list[str] = []
    for kind, t, start, end in _tokens(text):
        if kind in ("space", "comment"):
            continue
        if kind == "punct":
            if t in _OPEN:
                depth.append(_CLOSE[_OPEN.index(t)])
            elif t in _CLOSE:
                if not depth or depth.pop() != t:
                    raise _refused(
                        msg("its database can't be imported: a “{bracket}” that closes nothing"),
                        bracket=t,
                    )
            elif t == ";" and not depth:
                if toks:
                    yield toks
                toks = []
                continue
        toks.append(_Tok(kind, t, start, end))
    if depth:
        raise _refused(msg("its database can't be imported: brackets left open"))
    if toks:
        yield toks


def _refused(why: str, **values: str) -> PackageError:
    """`why`, a message, as the refusal of a backup's database."""
    return PackageError(why, **values)


def _name(tok: _Tok | None) -> str | None:
    """A table's name, as a word or quoted."""
    if tok is None:
        return None
    if tok.kind == "word":
        return tok.text
    if tok.kind == "name":
        return re.sub(r"\\(.)", r"\1", tok.text[1:-1], flags=re.S)
    return None


def _at(toks: list[_Tok], i: int) -> _Tok | None:
    return toks[i] if 0 <= i < len(toks) else None


def _start(toks: list[_Tok], creating: bool = False) -> tuple[int, str | None]:
    """How many of a statement's first tokens are its allowed beginning, names and all, and the
    table it names (None for one that names none). Refuses any other statement; with
    `creating`, `CREATE` too, which only adds a record."""
    first = toks[0].up
    # A definition is short; a statement of records is read only as far as its table.
    words = [t.up for t in (toks if first == "DEFINE" else toks[:5])]
    if words == ["OPTION", "IMPORT"] and len(toks) == 2:
        return 2, None
    if first == "DEFINE":
        what = words[1] if len(toks) > 1 else ""
        if what not in _DEFINES:
            if not what:
                raise _refused(
                    msg("its database can't be imported: it has a DEFINE that defines nothing")
                )
            raise _refused(msg("its database can't be imported: it has DEFINE {what}"), what=what)
        i = 2
        if words[i : i + 1] == ["OVERWRITE"]:
            i += 1
        elif words[i : i + 3] == ["IF", "NOT", "EXISTS"]:
            i += 3
        if what in ("ANALYZER", "PARAM"):
            return 2, None
        if what == "TABLE":
            at = i
        else:  # FIELD or INDEX: `… <its name> ON [TABLE] <table>`
            at = _after_idiom(toks, i)
            if at is None or words[at : at + 1] != ["ON"]:
                raise _refused(
                    msg("its database can't be imported: DEFINE {what} without a table's name"),
                    what=what,
                )
            at += 2 if words[at + 1 : at + 2] == ["TABLE"] else 1
        table = _name(_at(toks, at))
        if table is None:
            raise _refused(
                msg("its database can't be imported: DEFINE {what} without a table's name"),
                what=what,
            )
        return at + 1, table
    if first == "INSERT":
        i = 1
        for optional in ("RELATION", "IGNORE"):
            if words[i : i + 1] == [optional]:
                i += 1
        table = _name(_at(toks, i + 1)) if words[i : i + 1] == ["INTO"] else None
        after = _at(toks, i + 2)
        if table is None or (after is not None and after.kind == "colons"):
            raise _refused(
                msg("its database can't be imported: records inserted without a table's name")
            )
        return i + 2, table
    if first == "CREATE" and creating:
        i = 2 if words[1:2] == ["ONLY"] else 1
        table = _name(_at(toks, i))
        after = _at(toks, i + 1)
        if table is None or (after is not None and after.kind == "colons"):
            raise _refused(
                msg("its database can't be imported: records created without a table's name")
            )
        return i + 1, table
    raise _refused(msg("its database can't be imported: it runs {statement}"), statement=first)


def _after_idiom(toks: list[_Tok], i: int) -> int | None:
    """Where a field's or index's name, from `i`, ends: a name, then any `.part` (a name, a
    number or `*`) and bracketed part (`[*]`, `[0]`), so `a.on` is one name. None when it
    doesn't start with one."""
    if _name(_at(toks, i)) is None:
        return None
    i += 1
    while (t := _at(toks, i)) is not None:
        if t.text == "." and t.kind == "punct" and (n := _at(toks, i + 1)) is not None:
            if n.kind not in ("word", "name", "run") and n.text != "*":
                return None
            i += 2
        elif t.text == "[" and t.kind == "punct":
            depth = 0
            while (u := _at(toks, i)) is not None:
                depth += (u.text == "[") - (u.text == "]") if u.kind == "punct" else 0
                i += 1
                if depth == 0:
                    break
            else:
                return None
        else:
            break
    return i


def _a_name(toks: list[_Tok], i: int) -> bool:
    """Whether a statement's word at `i` is plainly a name: an object's key (`delete: 1`), a
    field or param (`.delete`, `$delete`), or a record's key (`actions:create,`)."""
    t, before, after = toks[i], _at(toks, i - 1), _at(toks, i + 1)
    if after is not None and after.text == ":" and after.kind == "punct":
        return True
    touching = before is not None and before.end == t.start
    if touching and before is not None and before.text in (".", "$"):
        ahead = _at(toks, i - 2)  # not a range's end (`1..DELETE notes`)
        return not (before.text == "." and ahead is not None and ahead.text == ".")
    if not (touching and before is not None and before.text == ":"):
        return False
    owner = _at(toks, i - 2)
    if owner is None or owner.end != before.start or owner.kind not in ("word", "name"):
        return False
    return after is None or (after.kind in ("punct", "run") and after.up[:1] in _AFTER_KEY)


def _defines(toks: list[_Tok], skip: int, table: str, own: set[str], here: Collection[str]) -> None:
    """Refuse a definition that replaces one here (`OVERWRITE`, which JIG's export never
    writes), or that acts on later writes (`ACTING`) to a table the backup doesn't define
    itself, or defines where one is (`here`) already; note a table it defines in `own`."""
    if _at(toks, 2) is not None and toks[2].up == "OVERWRITE":
        raise _refused(msg("its database can't be imported: it has DEFINE … OVERWRITE"))
    if toks[1].up == "TABLE" and table not in here:
        own.add(table)
    if table in own:
        return
    if found := acting(toks, skip):
        raise _refused(
            msg(
                "its database can't be imported: its {clause} acts on every later write to "
                "the table “{table}”, which it doesn't make"
            ),
            clause=found,
            table=table,
        )


def acting(toks: list[_Tok], skip: int) -> str | None:
    """The first word of a table's, field's or index's definition, after its table's name
    (`skip`), that acts on later writes (`ACTING`), or None."""
    words = ACTING.get(toks[1].up, frozenset())
    for i in range(skip, len(toks)):
        t = toks[i]
        if t.kind != "word" or t.up not in words or _a_name(toks, i):
            continue
        after = _at(toks, i + 1)
        if t.up == "PERMISSIONS" and after is not None and after.up in _PLAIN_PERMISSIONS:
            continue
        return t.up
    return None


def restorable(text: str, here: Collection[str] = (), creating: bool = False) -> list[str]:
    """The tables a backup's SurrealQL fills, in the order it names them, or a PackageError
    saying what in it can't be imported. A table in `here` exists already, so defining it
    makes nothing, and what acts on it is refused; with `creating`, a statement that only
    creates a record is allowed too (a file Import Database runs)."""
    tables: list[str] = []
    own: set[str] = set()  # the tables it defines itself
    for toks in _statements(text):
        skip, table = _start(toks, creating)
        if table is not None and table not in tables:
            tables.append(table)
        define = toks[0].up == "DEFINE"
        index = define and toks[1].up == "INDEX"
        permissions = False  # after PERMISSIONS, its `FOR select, …` lists
        listing: frozenset[str] | None = None  # the words a list there may hold
        for i in range(skip, len(toks)):
            t = toks[i]
            if t.kind != "word":
                listing = listing if t.up == "," else None
                continue
            # A list's words come one after its start or a comma.
            listed = toks[i - 1].up in (",", "FOR", "FIELDS", "COLUMNS")
            if listing is not None and listed and (not listing or t.up in listing):
                continue
            listing = None
            if define and t.up == "PERMISSIONS":
                permissions = True
            elif permissions and t.up == "FOR":
                listing = _PERMISSIONS
            elif index and t.up in ("FIELDS", "COLUMNS"):
                listing = frozenset()  # an index's fields, by name: any word
            if t.up == "FN" and (n := _at(toks, i + 1)) is not None and n.kind == "colons":
                raise _refused(msg("its database can't be imported: it calls a function"))
            # A script, `function() { … }`, whose JavaScript SurrealDB reads by its own rules.
            if t.up == "FUNCTION" and (n := _at(toks, i + 1)) is not None and n.text == "(":
                raise _refused(msg("its database can't be imported: it has a script"))
            if t.up in _STATEMENTS and not _a_name(toks, i):
                raise _refused(
                    msg("its database can't be imported: it runs {statement} inside {outer}"),
                    statement=t.up,
                    outer=toks[0].up,
                )
        if define and table is not None:
            _defines(toks, skip, table, own, here)
    return tables
