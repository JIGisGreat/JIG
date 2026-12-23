"""Material nodes (docs/nodes/materials.md), in 3D's Material and shader headings: MaterialX's own
nodes, made from its definitions (`jig.materials`) rather than written here (`nodes.py`), and Load
Material and Save Material (`files.py`)."""

from . import files, nodes

MODULES = (files, nodes)
