"""Data SurrealDB 2 wrote, moved to 3 (docs/architecture/database/server.md#data-from-surrealdb-2),
by SurrealDB's own route: served by the last 2.x (`releases.MOVING`), written out by its export for
3.x, and read in by 3.x. Its export does what changed between them (`type::thing` is
`type::record`, SEARCH indexes are FULLTEXT ones, ids are in backticks); MTREE indexes, which 3.x
dropped, are made HNSW ones here.

- **A folder** (`move`): `data/database/` is renamed `data/database-before-surrealdb-3.3/`, and
  never changed again. A copy of it in `data/database-moving/` is brought up to the last 2.x's
  storage (`surreal fix`, for a folder the embedded engine wrote before F7) and served, every
  namespace's databases are exported, and imported into a new folder there, which becomes
  `data/database/` once it's whole. While `database-moving/` is there the move isn't done, so a
  move cut short is begun again.
- **A file** (`converted`): an export JIG made under 2.x, an Export Database file or a backup's,
  has no `-- SurrealDB 3` line. It's read into a 2.x server in memory, exported for 3.x, read into
  a 3.x one, and written out again as JIG exports (`records.dump`)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import secrets
import shutil
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx2 as httpx

from ..files.changing import guard, remove
from ..messages import msg
from . import server
from .names import DatabaseError, Unavailable, _ident, message
from .releases import VERSION

log = logging.getLogger("jig")

BEFORE = "database-before-surrealdb-3.3"
WORK = "database-moving"
# In it once the move is done.
DONE = "done"
# The line JIG's exports carry from 3.x on (`records.dump`): one without it is from 2.x.
MARK = re.compile(r"^-- SurrealDB (\d+)\.", re.M)
EXPORT = "-- JIG database export"
# An MTREE index, which 3.x dropped: its fields, dimension and distance are an HNSW index's.
_MTREE = re.compile(
    r"^(DEFINE INDEX .+?) MTREE (DIMENSION \d+)( DIST (?:MINKOWSKI [\d.]+|\w+))?( TYPE \w+)?"
    r"[^;\n]*;",
    re.M,
)


def is_moving(folder: Path) -> bool:
    """A move begun and not yet done, which is begun again."""
    return (folder.parent / WORK).exists()


def from_2(text: str) -> bool:
    """An export JIG made under SurrealDB 2."""
    head = text[:500]
    return head.startswith(EXPORT) and not (
        (m := MARK.search(head)) is not None and int(m.group(1)) >= 3
    )


def hnsw(text: str) -> str:
    """An export with its MTREE indexes HNSW ones."""
    return _MTREE.sub(lambda m: f"{m[1]} HNSW {m[2]}{m[3] or ''}{m[4] or ''};", text)


async def move(new: Path, old: Path, folder: Path, password: str) -> None:
    """Move `folder`, which SurrealDB 2 wrote, to 3 (`new`) through the last 2.x (`old`)."""
    parent = folder.parent
    work, before = parent / WORK, parent / BEFORE
    if (work / DONE).exists():
        # It was moved, and stopped before the work was cleared.
        await asyncio.to_thread(remove, work)
        return
    if not work.exists():
        # 3.x's lock file, left as it refused the folder: 2.x has none.
        (folder / "LOCK").unlink(missing_ok=True)
        if before.exists():
            raise Unavailable(
                "The database in {folder} is from SurrealDB 2, and {before} is there already: "
                "move one of them aside",
                folder=folder,
                before=before,
            )
        work.mkdir()
    log.info(f"Moving the database to SurrealDB {VERSION}, the old one kept in {before}")
    if not before.exists():
        guard(folder)
        folder.rename(before)
    elif folder.exists():
        # Made since it was set aside (the connection makes the folder as it starts).
        await asyncio.to_thread(remove, folder)
    for p in list(work.iterdir()):
        await asyncio.to_thread(remove, p)
    copy, into = work / "from", work / "into"
    await asyncio.to_thread(shutil.copytree, before, copy)
    await server.run(old, "fix", f"surrealkv://{copy}")
    exports = await _out(await server.start(old, copy, password))
    s3 = await server.start(new, into, password)
    try:
        for (ns, db), text in exports.items():
            await _in(s3, ns, db, text)
    finally:
        await s3.stop()
    if folder.exists():
        await asyncio.to_thread(remove, folder)
    guard(folder)
    into.rename(folder)
    (work / DONE).touch()
    await asyncio.to_thread(remove, work)
    log.info("The database was moved to SurrealDB 3")


async def converted(
    text: str,
    new: Path,
    old: Path,
    write: Callable[[Callable[[str], Awaitable[Any]]], Awaitable[str]],
) -> str:
    """An export JIG made under 2.x, as 3.x reads it: `write` is given a call that runs a
    statement in the database it was read into, and writes it out (`records.dump`)."""
    from surrealdb import AsyncSurreal

    password = secrets.token_urlsafe(24)
    s2 = await server.start(old, None, password)
    try:
        await _in(s2, "t", "t", text)
        v3 = (await _out(s2, stop=False))[("t", "t")]
    finally:
        await s2.stop()
    s3 = await server.start(new, None, password)
    conn = AsyncSurreal(s3.url, timeout=None, reconnect=False, renew_access=False, streaming=False)
    try:
        await _in(s3, "t", "t", v3)
        await conn.connect(s3.url)
        await conn.signin({"username": "root", "password": password})
        await conn.use("t", "t")

        async def one(statement: str) -> Any:
            raw = await conn.query_raw(statement, {})
            if isinstance(raw, dict) and raw.get("error"):
                raise DatabaseError(message(Exception(raw["error"])))
            [r] = (raw.get("result") if isinstance(raw, dict) else raw) or [{}]
            if r.get("status") == "ERR":
                raise DatabaseError(message(Exception(r.get("result"))))
            return r.get("result")

        return await write(one)
    finally:
        with contextlib.suppress(Exception):
            await conn.close()
        await s3.stop()


def _client(s: server.Server, ns: str | None = None, db: str | None = None) -> httpx.AsyncClient:
    headers = {"Accept": "application/json"}
    if ns:
        headers["surreal-ns"] = ns
    if db:
        headers["surreal-db"] = db
    return httpx.AsyncClient(
        base_url=f"http://127.0.0.1:{s.port}",
        auth=(s.user, s.password),
        headers=headers,
        timeout=None,
    )


# What failed, a sentence each, as translated: its `{error}` what the server said.
COULDNT_READ = msg("Couldn't read the database: {error}")
COULDNT_MAKE = msg("Couldn't make the database: {error}")
COULDNT_EXPORT = msg("Couldn't export the database {name}: {error}")
COULDNT_IMPORT = msg("Couldn't import the database {name}: {error}")


def _checked(r: httpx.Response, failed: str, **values: str) -> Any:
    """The answer to an import or a query, raising the first error in it as `failed` says."""
    try:
        body = r.json()
    except ValueError:
        body = r.text
    errors = [x for x in body if x.get("status") == "ERR"] if isinstance(body, list) else []
    if errors or r.status_code >= 400:
        said = errors[0].get("result") if errors else body
        if isinstance(said, dict):
            said = said.get("information") or said.get("description") or said
        raise DatabaseError(failed, error=str(said).strip(), **values)
    return body


async def _out(s: server.Server, stop: bool = True) -> dict[tuple[str, str], str]:
    """Every namespace's databases, exported for 3.x (stopping the server after if `stop`)."""
    out: dict[tuple[str, str], str] = {}
    try:
        async with _client(s) as c:
            [root] = _checked(await c.post("/sql", content="INFO FOR ROOT"), COULDNT_READ)
            for ns in root["result"].get("namespaces") or {}:
                ask = f"USE NS {_ident(ns)}; INFO FOR NS"
                info = _checked(await c.post("/sql", content=ask), COULDNT_READ)[-1]
                for db in info["result"].get("databases") or {}:
                    async with _client(s, ns, db) as d:
                        r = await d.post("/export", json={"v3": True})
                        if r.status_code >= 400:
                            _checked(r, COULDNT_EXPORT, name=f"{ns}/{db}")
                        out[ns, db] = hnsw(r.text)
    finally:
        if stop:
            await s.stop()
    return out


async def _in(s: server.Server, ns: str, db: str, text: str) -> None:
    """Import `text` into `ns`/`db`, made first."""
    define = (
        f"DEFINE NAMESPACE IF NOT EXISTS {_ident(ns)}; USE NS {_ident(ns)}; "
        f"DEFINE DATABASE IF NOT EXISTS {_ident(db)}"
    )
    async with _client(s) as c:
        _checked(await c.post("/sql", content=define), COULDNT_MAKE)
    if not re.match(r"\s*(--[^\n]*\n\s*)*OPTION IMPORT\s*;", text):
        text = f"OPTION IMPORT;\n{text}"
    async with _client(s, ns, db) as c:
        _checked(await c.post("/import", content=text.encode()), COULDNT_IMPORT, name=f"{ns}/{db}")
