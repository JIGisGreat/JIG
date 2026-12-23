"""Endpoints: JIG's own docs (docs/editors/docs.md#the-docs). A thin adapter over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from fastapi import FastAPI

from .common import Engine, aop, op


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    # Under `/api/docs/`, as `/api/docs` itself is FastAPI's page of the API.
    @app.get("/api/docs/map")
    def doc_map() -> dict:
        return op(ops.doc_map)

    # A page by its path in the set, or one of its sections by its heading's anchor or words;
    # without subsections, only its own text.
    @app.get("/api/docs/page")
    def read_doc(path: str = "", heading: str = "", subsections: bool = True) -> dict:
        return op(ops.read_doc, path, heading, subsections)

    # Sections found by words, meaning or both (docs/editors/docs.md#search).
    @app.get("/api/docs/search")
    async def search_docs(
        query: str, by: str = "words", limit: int = 5, within: float = 0.0, download: bool = True
    ) -> dict:
        return await aop(ops.search_docs, query, by, limit, within, download)
