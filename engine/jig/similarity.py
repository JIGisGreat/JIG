"""Embeddings compared, without a table to search: how close two texts are, and which of some
labels a text is nearest, for Similarity and Classify
(docs/ai/models/replies-and-embeddings.md#comparing-embeddings)."""

from __future__ import annotations

import asyncio
import json
import math
from collections.abc import Awaitable, Callable

# A text's vector, from an embedding model.
Embedder = Callable[[str], Awaitable[list[float]]]


def closeness(a: list[float], b: list[float]) -> float:
    """How close two vectors point, from 0 to 1: their cosine similarity, with below 0 (texts
    unalike, which a text model rarely gives) counted as 0. 1 is 1 less Search Records by
    Vector's cosine distance."""
    if len(a) != len(b):
        raise ValueError(
            f"The embeddings have {len(a)} and {len(b)} dimensions, so they're from different "
            "models: embed both with one"
        )
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    size = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return min(max(dot / size, 0.0), 1.0) if size else 0.0


def as_vector(value: str) -> list[float] | None:
    """A JSON list of numbers is an embedding already (Embed's Vector, linked); any other text
    is None, to be embedded."""
    if not value.lstrip().startswith("["):
        return None
    try:
        found = json.loads(value)
    except ValueError:
        return None
    if not isinstance(found, list) or not found:
        return None
    if not all(isinstance(x, int | float) and not isinstance(x, bool) for x in found):
        return None
    return [float(x) for x in found]


def labels_of(value: str) -> list[str]:
    """Labels from a JSON list of texts, or one a line: trimmed, the empty and repeated left
    out."""
    found: object = None
    if value.lstrip().startswith("["):
        try:
            found = json.loads(value)
        except ValueError:
            found = None
    lines = found if isinstance(found, list) else value.splitlines()
    return list(dict.fromkeys(t for t in (str(x).strip() for x in lines) if t))


async def vectors(embed: Embedder, texts: list[str]) -> list[list[float]]:
    """Each text's vector, or the text itself when it's one, each text embedded once."""
    given = [as_vector(t) for t in texts]
    asked = list(dict.fromkeys(t for t, v in zip(texts, given, strict=True) if v is None))
    got = dict(zip(asked, await asyncio.gather(*(embed(t) for t in asked)), strict=True))
    return [v if v is not None else got[t] for t, v in zip(texts, given, strict=True)]


async def similarity(embed: Embedder, a: str, b: str) -> float:
    """How close two texts or embeddings are in meaning, from 0 to 1."""
    first, second = await vectors(embed, [a, b])
    return closeness(first, second)


async def classify(embed: Embedder, text: str, labels: list[str]) -> list[tuple[str, float]]:
    """Every label with how close the text is to it, nearest first (in the labels' order where
    they're as close)."""
    if not labels:
        raise ValueError("Classify needs labels to choose from, one a line")
    found, *each = await vectors(embed, [text, *labels])
    scored = [(label, closeness(found, v)) for label, v in zip(labels, each, strict=True)]
    return sorted(scored, key=lambda s: -s[1])
