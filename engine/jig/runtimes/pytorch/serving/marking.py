"""Segment's marks as SAM 2's objects (docs/ai/models/editing-images.md#segmenting). Plain Python,
read by the worker (`segment.py`) and by the engine's tests."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def objects(
    points: Sequence[Sequence[float]], boxes: Sequence[Sequence[float]]
) -> list[dict[str, Any]]:
    """What's marked as objects, each `{box, points}`: each box with the points inside it (the
    smallest box holding a point has it), then the points to include in no box as one more. A
    point to leave out in no box is left out of every object, so it never makes one of its own."""
    found: list[dict[str, Any]] = [{"box": b, "points": []} for b in boxes]
    loose: list[Sequence[float]] = []
    for p in points:
        holding = [
            o
            for o in found
            if o["box"][0] <= p[0] <= o["box"][2] and o["box"][1] <= p[1] <= o["box"][3]
        ]
        if holding:
            smallest = min(
                holding, key=lambda o: (o["box"][2] - o["box"][0]) * (o["box"][3] - o["box"][1])
            )
            smallest["points"].append(p)
        else:
            loose.append(p)
    if any(int(p[2]) for p in loose):
        found.append({"box": None, "points": [p for p in loose if int(p[2])]})
    out = [p for p in loose if not int(p[2])]
    for o in found:
        o["points"] += out
    return found
