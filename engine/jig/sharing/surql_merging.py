"""A backup's database as it's run over the user's (docs/library/sharing/importing.md#what-only-a-
backup-carries): read statement by statement, as `surql.py` checks it, so nothing in how it's
written (a line indented, two on a line) changes what's done. The tables here keep their own
definitions: the backup's fields for them, and any of its definitions that act on later writes
(`surql.ACTING`), are left out, so those act only on the tables it makes; an index that only finds
records is added. With `ignore`, a backup's Keep Both, records whose ids are taken are left as they
are."""

from __future__ import annotations

from collections.abc import Collection

from .surql import _start, _statements, acting


def merged(text: str, here: Collection[str], ignore: bool = False) -> str:
    """`text`, checked already (`restorable`), without its fields of the tables in `here` and
    what acts on later writes to them; every definition kept if there's one already
    (`IF NOT EXISTS`), and with `ignore` every insert made `IGNORE`."""
    out: list[str] = []
    for toks in _statements(text):
        skip, table = _start(toks)
        words = [t.up for t in toks[:4]]
        statement = text[toks[0].start : toks[-1].end]
        if words[0] == "DEFINE":
            if table in here and (words[1] == "FIELD" or acting(toks, skip)):
                continue
            if words[2:4] != ["IF", "NOT"]:
                at = toks[1].end - toks[0].start
                statement = f"{statement[:at]} IF NOT EXISTS{statement[at:]}"
        elif words[0] == "INSERT" and ignore and "IGNORE" not in words[1:3]:
            at = (toks[1] if words[1] == "RELATION" else toks[0]).end - toks[0].start
            statement = f"{statement[:at]} IGNORE{statement[at:]}"
        out.append(f"{statement};")
    return "\n".join(out) + "\n"
