"""JIG's docs embedded, for Search Docs by meaning (docs/editors/docs.md#search).

A `doc_page` record is a page as it was embedded: its path in the set (its key too), a hash of
its text, and the model. A `doc_chunk` record is a piece of one of its sections with its vector:
the page, the section's anchor (empty for the text before the first heading), its place in the
section (`n`), the model, and the vector in a field named for its dimensions (`v768`), each
such field with an HNSW index of its own, as chats' chunks are (`chats/chunks.py`). A page whose
text or model changes has its chunks made again, and one gone from the set has them deleted.
They're JIG's own, in `system`, made again from the docs whenever they're missing.
"""

from __future__ import annotations

from typing import Any

from .database import Database, plain

DEFINE = """
DEFINE TABLE IF NOT EXISTS doc_page SCHEMALESS;
DEFINE TABLE IF NOT EXISTS doc_chunk SCHEMALESS;
DEFINE INDEX IF NOT EXISTS doc_chunk_page ON doc_chunk FIELDS page;
"""


def vector_field(dimensions: int) -> str:
    return f"v{int(dimensions)}"


class DocChunkStore:
    def __init__(self, db: Database):
        self.db = db
        self._defined = -1

    def forget_tables(self) -> None:
        """Its tables were removed (Delete Everything): define them again on the next call."""
        self._defined = -1

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        """Run SurrealQL in `system` as root, defining the tables first on a new connection."""
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
        return plain(await self.db.one("root", text, variables))

    async def embedded(self) -> dict[str, tuple[str, str]]:
        """Every page embedded: its hash and model, by path."""
        rows = await self._run("SELECT path, hash, model FROM doc_page")
        return {r["path"]: (r.get("hash") or "", r.get("model") or "") for r in rows or []}

    async def keep(
        self, path: str, digest: str, model: str, chunks: list[tuple[str, int, list[float]]]
    ) -> None:
        """Keep a page's chunks, each its section's anchor, place and vector, embedded with
        `model`, in place of any it had. One call to the database."""
        by_length: dict[int, list[dict[str, Any]]] = {}
        for at, n, v in chunks:
            by_length.setdefault(len(v), []).append({"at": at, "n": n, "v": [float(x) for x in v]})
        steps = []
        for d in sorted(by_length):
            field = vector_field(d)
            steps.append(
                f"DEFINE INDEX IF NOT EXISTS doc_chunk_{field} ON doc_chunk "
                f"FIELDS {field} HNSW DIMENSION {d} DIST COSINE;"
            )
        steps.append("DELETE doc_chunk WHERE page = $path RETURN NONE;")
        for d in sorted(by_length):
            steps.append(
                f"FOR $c IN $made{d} {{ CREATE doc_chunk SET page = $path, at = $c.at, "
                f"n = $c.n, model = $model, {vector_field(d)} = $c.v RETURN NONE; }};"
            )
        steps.append(
            "UPSERT type::record('doc_page', $path) SET path = $path, hash = $hash, "
            "model = $model RETURN NONE;"
        )
        variables: dict[str, Any] = {"path": path, "hash": digest, "model": model}
        variables.update({f"made{d}": made for d, made in by_length.items()})
        await self._run(" ".join(steps), variables)

    async def drop(self, paths: list[str]) -> None:
        """Forget pages gone from the set, with their chunks."""
        if paths:
            await self._run(
                "DELETE doc_chunk WHERE page IN $paths RETURN NONE; "
                "DELETE doc_page WHERE path IN $paths RETURN NONE;",
                {"paths": paths},
            )

    async def near(self, model: str, vector: list[float], limit: int) -> list[dict[str, Any]]:
        """The sections whose chunks embedded with `model` are nearest `vector`, nearest
        first, each `{page, at, distance}`, its nearest chunk's cosine distance. None before
        any chunk of its length."""
        field = vector_field(len(vector))
        info = await self._run("INFO FOR TABLE doc_chunk") or {}
        if f"doc_chunk_{field}" not in (info.get("indexes") or {}):
            return []
        # A section has a chunk or more, so more are asked for than sections wanted.
        k = max(1, int(limit)) * 4
        rows = await self._run(
            f"SELECT page, at, vector::distance::knn() AS distance FROM doc_chunk "
            f"WHERE model = $model AND {field} <|{k},{max(40, k)}|> $q ORDER BY distance",
            {"model": model, "q": [float(x) for x in vector]},
        )
        best: dict[tuple[str, str], float] = {}
        for r in rows or []:
            best.setdefault((r["page"], r.get("at") or ""), float(r.get("distance") or 0.0))
        return [{"page": p, "at": a, "distance": d} for (p, a), d in best.items()]
