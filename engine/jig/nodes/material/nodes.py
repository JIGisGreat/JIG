"""MaterialX's nodes, one class for each node its definitions have, made by `jig.materials`'
`making.py` and put here, where the registry finds them (docs/nodes/materials.md#the-nodes)."""

from ...materials import making

globals().update({cls.__name__: cls for cls in making.classes(__name__)})
