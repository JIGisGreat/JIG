"""Fields (docs/graph/fields.md): a value that describes a calculation, worked out for each
element by the geometry node it's given to, as Blender's: the value and its links (`value.py`),
JIG's math and colour nodes' operations on it (`scalar_ops.py`, `vector_ops.py`, `colour_ops.py`,
a constant's worked out once by `once.py`), and its working out in NumPy (`evaluate.py`,
`colour_eval.py`) over a domain of a geometry (`context.py`), what it reads given by the run
(`sources.py`). Where it's worked out: on the elements a node changes (`applied.py`, `placed.py`),
captured (`captured.py`), elsewhere, as the sampling nodes look (`elsewhere.py`); MaterialX's
patterns and images (`noise.py`, `worley.py`, `pattern_eval.py`, `image_eval.py`), its node
graphs as their nodes (`expanded.py`); and what a material can't read of it, stored
(`into_material.py`)."""

from .context import Context
from .evaluate import evaluated
from .value import TYPES, any_field, constant, converted, is_field, made, type_of

__all__ = [
    "TYPES",
    "Context",
    "any_field",
    "constant",
    "converted",
    "evaluated",
    "is_field",
    "made",
    "type_of",
]
