"""sRGB's transfer functions, IEC 61966-2-1's, for one number or an array alike: a value as
stored made linear, and a linear value made sRGB, clipped to 0 to 1 first, as what's made
back is stored. An array keeps its dtype, so float32 pictures stay float32."""

from __future__ import annotations

from typing import overload

import numpy as np


@overload
def to_linear(s: float) -> float: ...
@overload
def to_linear(s: np.ndarray) -> np.ndarray: ...
def to_linear(s: float | np.ndarray) -> float | np.ndarray:
    """sRGB made linear. Below 0 stays on the straight part; past 1 follows the curve."""
    if isinstance(s, np.ndarray):
        curve = ((np.maximum(s, 0.04045) + 0.055) / 1.055) ** 2.4
        return np.where(s <= 0.04045, s / 12.92, curve).astype(s.dtype, copy=False)
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


@overload
def to_srgb(v: float) -> float: ...
@overload
def to_srgb(v: np.ndarray) -> np.ndarray: ...
def to_srgb(v: float | np.ndarray) -> float | np.ndarray:
    """Linear made sRGB, clipped to 0 to 1 first (NaN stays NaN in an array)."""
    if isinstance(v, np.ndarray):
        c = np.clip(v, 0.0, 1.0)
        curve = 1.055 * np.maximum(c, 0.0031308) ** (1 / 2.4) - 0.055
        return np.where(c <= 0.0031308, c * 12.92, curve).astype(v.dtype, copy=False)
    c = min(max(v, 0.0), 1.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
