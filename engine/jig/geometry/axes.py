"""glTF's and OBJ's space, Y up, and Blender's, Z up, which JIG's geometry is in: as Blender's
importers turn one into the other, and its exporters back. A texture's V runs down in glTF and up
in Blender, so it's turned over too."""

from __future__ import annotations

import numpy as np

# Y up to Z up: x stays, y is -z, z is y.
TO_Z = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], np.float64)
TO_Y = TO_Z.T


def vectors(v: np.ndarray, matrix: np.ndarray = TO_Z) -> np.ndarray:
    """Points or directions (n, 3), or the first three of (n, 4), turned."""
    out = np.array(v, np.float32, copy=True)
    out[:, :3] = v[:, :3] @ matrix[:3, :3].T
    return out


def transforms(t: np.ndarray, matrix: np.ndarray = TO_Z) -> np.ndarray:
    """Transforms (n, 4, 4) made to work in the other space."""
    return (matrix @ t.astype(np.float64) @ matrix.T).astype(np.float32)


def flip_v(uv: np.ndarray) -> np.ndarray:
    out = np.array(uv, np.float32, copy=True)
    out[:, 1] = 1.0 - out[:, 1]
    return out
