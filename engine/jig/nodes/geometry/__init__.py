"""Geometry nodes (docs/nodes/geometry/README.md), in the Add menu's 3D: geometry passes as its
reference, `geometry:<id>`, with its counts, and a 3D file's path is geometry too. Load Geometry
reads a glTF, GLB, OBJ or USD file into the cache and Geometry Info says what one is (`read.py`),
and Save Geometry writes one as GLB, glTF or USD (`save.py`), over the `load_geometry`,
`geometry_info` and `save_geometry` operations. Load 3D Model and Generate Geometry make a
shape of a picture with TripoSG on the image runtime (`generate.py`,
docs/ai/models/sound-and-3d.md#generating-geometry). Blender's mesh primitives and Points make
geometry of their values (`primitives.py`, `lines.py`); Transform Geometry, Join Geometry, Bounding
Box and Set Position change one, and Set Shade Smooth how it's drawn (`operations.py`), and Realize
Instances and Translate, Rotate and Scale Instances its instances (`instances.py`); Distribute
Points on Faces, Mesh to Points and Instance on Points make points and instances of them
(`points.py`); Store and Remove Named Attribute, Attribute Statistic and Domain Size store, remove
and read attributes (`attributes.py`); Position, Normal, Index, ID and Named Attribute read the
geometry as fields (`field_inputs.py`), Capture Attribute, Evaluate on Domain, Evaluate at Index and
Accumulate Field keep them and read them elsewhere (`captured.py`), and the sampling nodes read
another geometry's (`sample.py`, `surface_sample.py`); Mesh Boolean cuts meshes by one another
(`boolean.py`). What more than one of these modules needs, checks of values, geometry in and
kept, and shared sockets, is in `common.py`, which holds no nodes."""

from . import (
    attributes,
    boolean,
    captured,
    field_inputs,
    generate,
    instances,
    lines,
    operations,
    points,
    primitives,
    read,
    sample,
    save,
    surface_sample,
)

MODULES = (
    read, save, primitives, lines, operations, instances, points, attributes, field_inputs,
    captured, sample, surface_sample, boolean, generate,
)  # fmt: skip
