"""The Curve socket's value and Blender's curve mapping (docs/graph/nodes/input-widgets.md#curves):
`curves`, held to the cases the editor's twin reads too (`src/lib/utils/curve_map_cases.json`)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from jig import curves, types

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "src/lib/utils/curve_map_cases.json").read_text())


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["name"])
def test_a_curve_evaluates_as_the_editor_draws_it(case):
    t = curves.table(case["points"], CASES["clip"], case["extend"] == "extrapolated")
    assert np.allclose(t.evaluate(np.array(case["x"])), case["y"], atol=1e-9)


def test_handles_shape_the_curve_as_blender_s():
    clip = curves.default()["clip"]
    line = curves.table(curves.line(), clip, True)
    x = np.linspace(-1, 2, 31)
    assert np.allclose(line.evaluate(x), x)  # extrapolated past its ends
    flat = curves.table([{"x": 0.2, "y": 0.3}, {"x": 0.8, "y": 0.6}], clip, False)
    assert flat.evaluate(np.array([0.0, 1.0])).tolist() == [0.3, 0.6]
    # Between two vector handles a segment is straight.
    points = [{"x": 0, "y": 0.2, "handle": "vector"}, {"x": 0.5, "y": 0.9, "handle": "vector"}]
    sharp = curves.table([*points, {"x": 1, "y": 0.4}], clip, True)
    assert sharp.evaluate(np.array([0.25]))[0] == pytest.approx(0.55, abs=1e-3)
    # An auto clamped peak doesn't overshoot it; an auto one does.
    peak = [{"x": 0, "y": 0}, {"x": 0.5, "y": 1}, {"x": 0.7, "y": 0.2}, {"x": 1, "y": 0}]
    over = curves.table(peak, clip, True).evaluate(np.linspace(0.4, 0.6, 41)).max()
    peak[1]["handle"] = "auto_clamped"
    held = curves.table(peak, clip, True).evaluate(np.linspace(0.4, 0.6, 41)).max()
    assert over > 1.0 and held == pytest.approx(1.0, abs=1e-6)


def test_the_channel_curve_comes_before_the_combined():
    clip = curves.default()["clip"]
    half = curves.table([{"x": 0, "y": 0}, {"x": 1, "y": 0.5}], clip, True)
    steps = curves.table(
        [{"x": 0, "y": 0, "handle": "vector"}, {"x": 0.5, "y": 1}, {"x": 1, "y": 1}], clip, True
    )
    both = curves.premultiplied(half, steps)
    assert both.evaluate(np.array([1.0]))[0] == pytest.approx(steps.evaluate(np.array([0.5]))[0])


def test_a_value_is_made_whole_and_converts_from_json():
    m = curves.normalize({"curves": {"r": [[1, 1], [0, 0.5, "vector"], "no"]}, "tone": "x"}, "rgb")
    assert list(m["curves"]) == ["c", "r", "g", "b"]
    assert m["curves"]["r"] == [{"x": 0.0, "y": 0.5, "handle": "vector"}, {"x": 1.0, "y": 1.0}]
    assert m["tone"] == "standard" and m["extend"] == "extrapolated"
    text = json.dumps({"curves": {"c": [[0, 1], [1, 0]]}})
    assert types.convert(text, "json", "curve")["curves"]["c"][0] == {"x": 0.0, "y": 1.0}
    assert types.can_convert("curve", "json")
    with pytest.raises(TypeError):
        curves.normalize([1, 2])
