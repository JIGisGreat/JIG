"""JIG's docs searched (docs/editors/docs.md#search): their sections by words, read from the
pages, and by meaning, from chunks embedded while nothing runs, as chats are
(`chat_chunks.py`, which runs this part's step after its own); and Search Docs."""

from __future__ import annotations

import hashlib
import math
from functools import cached_property
from typing import Any

from .. import doc_set, matching
from ..chunking import split_chunks
from ..doc_chunks import DocChunkStore
from .base import Invalid, OperationsBase
from .chat_chunks import BY, CHUNK_OVERLAP, CHUNK_SIZE, expected, fused

# What a page's chunks are made by, in its hash, so changing how they're made makes them again.
MADE = f"{CHUNK_SIZE}/{CHUNK_OVERLAP}/1"
# The most words of a query looked for, as Search Chat History's.
MOST_WORDS = 32
# BM25's constants, as search engines usually have them; and a word in a section's heading,
# and in its page's title, counts as this much of the most a word in its text can.
K1, B = 1.2, 0.75
HEADING, TITLE = 2 * (K1 + 1), 0.5 * (K1 + 1)
# English's commonest words, which say nothing of what a section is about and are found inside
# others ("the" in "Themes"): left out of a search by words, which a query of nothing else
# finds nothing by. The docs are in English, so these are too.
STOP_WORDS = frozenset(
    [
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "its",
        "my",
        "of",
        "on",
        "or",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "this",
        "to",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
    ]
)


def _hash(page: doc_set.Page) -> str:
    return hashlib.sha256("\n".join((MADE, *page.lines)).encode()).hexdigest()


def _place(path: str, at: str) -> str:
    return f"{path}#{at}" if at else path


class DocSearchOps(OperationsBase):
    # The pages to embed next, worked out when the embedding loop wakes; None until then.
    _docs_due: list[str] | None = None
    _docs_failed = ""

    @cached_property
    def doc_chunks(self) -> DocChunkStore:
        return DocChunkStore(self.database)

    def look_at_docs(self) -> None:
        """Look again for pages to embed, the next time the embedding loop steps: it wakes at
        least once a minute, so a source tree's docs are embedded soon after they're written."""
        self._docs_due = None

    async def _embed_docs(self) -> int:
        """Embed a page, while nothing runs and the embedding model is there, as chats are
        (`_embed_some`): one whose text or model changed, or that's new. Pages gone from the
        set are forgotten as the pages to embed are worked out. How many were embedded: 0 when
        none are to do now. A failure is said once in the log and tried again later."""
        model = self._embedder()
        if model is None or not self._idle():
            return 0
        docs = doc_set.JIG
        try:
            if self._docs_due is None:
                with self._db():
                    kept = await self.doc_chunks.embedded()
                paths = docs.paths()
                with self._db():
                    await self.doc_chunks.drop([p for p in kept if p not in paths])
                self._docs_due = [p for p in paths if kept.get(p) != (_hash(docs.page(p)), model)]
            if not self._docs_due:
                return 0
            path = self._docs_due.pop(0)
            page = docs.page(path)
            chunks = []
            for section in page.sections():
                heading = (
                    page.title if section.name == page.title else f"{page.title} › {section.name}"
                )
                for n, text in enumerate(split_chunks(section.text, CHUNK_SIZE, CHUNK_OVERLAP)):
                    chunks.append(
                        (section.anchor, n, await self.embed(model, f"{heading}\n\n{text}"))
                    )
            with self._db():
                await self.doc_chunks.keep(path, _hash(page), model, chunks)
        except KeyError:
            return 1  # the page went while it was embedded; it's forgotten on the next look
        except Exception as e:
            self._docs_due = []
            said = str(e) if expected(e) else f"{type(e).__name__}: {e}"
            if said != self._docs_failed:
                self._docs_failed = said
                self.log.warning(f"Couldn't embed JIG's docs for search: {said}", source="jig")
            return 0
        self._docs_failed = ""
        return 1

    async def search_docs(
        self,
        query: str,
        by: str = "words",
        limit: int = 5,
        within: float = 0.0,
        download: bool = True,
    ) -> dict[str, Any]:
        """Sections of JIG's docs found by the words of `query`, its meaning, or both, the best
        `limit`: each its page, the page's title, its heading's anchor (empty for the text
        before the first) and words, its text, and `distance` when found by meaning (none for
        words alone). `within` keeps those at most that cosine distance (0: any); without
        `download`, JIG's own embedding model isn't downloaded for it, and meaning finds nothing
        until it is."""
        if by not in BY:
            raise Invalid("By is one of {list}, not {by}", list=", ".join(BY), by=repr(by))
        limit = max(1, min(int(limit), 100))
        query = query.strip()
        if not query:
            return {"found": []}
        docs = doc_set.JIG
        # In the map's order, which words' ties keep.
        paths = [p["path"] for g in docs.groups() for p in g["pages"]]
        sections = {
            _place(p, s.anchor): (docs.page(p), s) for p in paths for s in docs.page(p).sections()
        }
        worded = _with_words(query, sections) if by != "meaning" else []
        meant: list[dict[str, Any]] = []
        model = self.used_models()["embedding"] if download else self._embedder()
        if by != "words" and model is not None:
            vector = await self.embed(model, query)
            with self._db():
                near = await self.doc_chunks.near(model, vector, limit)
            meant = [
                {"id": _place(n["page"], n["at"]), "distance": n["distance"]}
                for n in near
                if within <= 0 or n["distance"] <= within
            ]
        found = []
        for hit in fused(worded, meant):
            got = sections.get(hit["id"])
            if got is None:
                continue  # embedded before the page changed, and not again yet
            page, section = got
            found.append(
                {
                    "id": hit["id"],
                    "page": page.path,
                    "title": page.title,
                    "heading": section.anchor,
                    "name": section.name,
                    "text": section.text,
                    "distance": hit["distance"],
                }
            )
            if len(found) == limit:
                break
        return {"found": found}


def _with_words(
    query: str, sections: dict[str, tuple[doc_set.Page, doc_set.Section]]
) -> list[dict[str, Any]]:
    """Sections with every word of `query` in their page's title, their heading or their text,
    its first `MOST_WORDS` different ones but its stop words, best first: ranked by BM25 over
    the sections' text, as search engines rank, a word in the heading counting as `HEADING` and
    one in the page's title as `TITLE` of the best a text gives; ties in the map's order."""
    said = (w.strip("?!.,;:'\"") for w in matching.query_words(query))
    words = list(dict.fromkeys(w for w in said if w and w not in STOP_WORDS))[:MOST_WORDS]
    if not words:
        return []
    counted = []
    for page, section in sections.values():
        text = section.text.lower()
        counted.append(
            (
                [text.count(w) for w in words],
                [section.name.lower().count(w) for w in words],
                [page.title.lower().count(w) for w in words],
                len(text),
            )
        )
    n = len(counted) or 1
    average = sum(c[3] for c in counted) / n or 1
    idf = [
        math.log(1 + (n - df + 0.5) / (df + 0.5))
        for df in (sum(1 for c in counted if any(x[i] for x in c[:3])) for i in range(len(words)))
    ]
    scored = []
    for order, (place, (text, heading, title, length)) in enumerate(
        zip(sections, counted, strict=True)
    ):
        if not all(t or h or ti for t, h, ti in zip(text, heading, title, strict=True)):
            continue
        norm = K1 * (1 - B + B * length / average)
        score = 0.0
        for i, tf in enumerate(text):
            best = tf * (K1 + 1) / (tf + norm) + HEADING * min(heading[i], 1)
            score += idf[i] * (best + TITLE * min(title[i], 1))
        scored.append((-score, order, place))
    scored.sort()
    return [{"id": place} for _, _, place in scored]
