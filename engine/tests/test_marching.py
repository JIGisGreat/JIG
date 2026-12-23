"""Marching cubes' table (`runtimes/pytorch/serving/marching.py`,
docs/ai/models/sound-and-3d.md#generating-geometry), its cases tried without torch, which the engine
hasn't: each case's surface is closed but where it meets the cube's faces, what it leaves open on a
face is closed by the next cube's, and it faces away from the corners above the level. The surface
itself is tried by hand, in the worker."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

SERVING = Path(__file__).parents[1] / "jig/runtimes/pytorch/serving"
_spec = importlib.util.spec_from_file_location("marching", SERVING / "marching.py")
assert _spec is not None and _spec.loader is not None
marching = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(marching)


def _open(case: int) -> set[tuple[int, int]]:
    """The case's sides that no other of its triangles shares, each as its two edges."""
    sides = [(t[i], t[(i + 1) % 3]) for t in marching._case(case) for i in range(3)]
    assert len(set(sides)) == len(sides), f"case {case} has a side twice the same way"
    return {s for s in sides if (s[1], s[0]) not in sides}


def _on_face(edge: int, axis: int, side: int) -> bool:
    corner, along = marching.EDGES[edge]
    return along != axis and (corner >> axis & 1) == side


def _across(edge: int, axis: int) -> int:
    """An edge on a cube's far face along `axis` as the next cube's, on its near face."""
    corner, along = marching.EDGES[edge]
    return marching.EDGES.index((corner & ~(1 << axis), along))


def test_each_case_is_closed_but_on_the_cubes_faces():
    for case in range(256):
        crossed = {
            marching.EDGES.index((c, a))
            for c, a in marching.EDGES
            if (case >> c & 1) != (case >> (c | 1 << a) & 1)
        }
        assert {e for t in marching._case(case) for e in t} == crossed, case
        for a, b in _open(case):
            assert any(
                _on_face(a, axis, side) and _on_face(b, axis, side)
                for axis in range(3)
                for side in (0, 1)
            ), f"case {case} is open inside the cube"


def test_what_a_case_leaves_open_on_a_face_the_next_cube_closes():
    for axis in range(3):
        far = [c for c in range(8) if c >> axis & 1]
        for left in range(256):
            for low in range(16):
                # The next cube's near corners are this one's far ones; its far ones any.
                right = sum(1 << (c & ~(1 << axis)) for c in far if left >> c & 1)
                right |= sum(1 << c for i, c in enumerate(far) if low >> i & 1)
                mine = {
                    (_across(a, axis), _across(b, axis))
                    for a, b in _open(left)
                    if _on_face(a, axis, 1) and _on_face(b, axis, 1)
                }
                theirs = {
                    (b, a) for a, b in _open(right) if _on_face(a, axis, 0) and _on_face(b, axis, 0)
                }
                assert mine == theirs, (axis, left, right)


def test_it_faces_away_from_the_corners_above():
    def middle(edge: int) -> np.ndarray:
        corner, along = marching.EDGES[edge]
        at = np.array([corner & 1, corner >> 1 & 1, corner >> 2 & 1], float)
        at[along] += 0.5
        return at

    for corner in range(8):
        above = np.array([corner & 1, corner >> 1 & 1, corner >> 2 & 1], float)
        (triangle,) = marching._case(1 << corner)
        p = [middle(e) for e in triangle]
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        assert normal @ (p[0] - above) > 0, corner
