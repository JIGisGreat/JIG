"""The editor's twin of `coerce()` (`src/lib/editors/layout/coerce.ts`), which a widget's values and
the Dashboard wiring's logic nodes are converted by, held to the engine's by the cases both read.
Text is Python's `str()`, which the editor writes alike (`True`, `['a', 1]`). A case that fails
is one `coerce()` gives back as it was, which a node then can't use."""

import json
import math
from pathlib import Path

import pytest

from jig.coercion import coerce

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "src/lib/editors/layout/coerce-cases.json").read_text())
NUMBERS = {"inf": math.inf, "-inf": -math.inf}
# Types `coerce()` makes text with `str()`: a list or an object as Python writes one, not JSON.
TEXT = {"string", "enum", "model"}


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c['value']!r} {c['type']}")
def test_the_editor_converts_values_as_the_engine_does(case):
    got = coerce(case["value"], case["type"])
    if case.get("fails"):
        assert got == case["value"] and type(got) is type(case["value"])
    elif case.get("gives_number") == "nan":
        assert isinstance(got, float) and math.isnan(got)
    elif "gives_number" in case:
        assert got == NUMBERS[case["gives_number"]]
    else:
        assert got == case["gives"]
        assert isinstance(got, str) == (case["type"] in TEXT)
