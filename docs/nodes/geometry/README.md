# Geometry

> Status: **Implemented**: the Geometry value; Load Geometry, Geometry Info and Save Geometry, for glTF, GLB, OBJ and USD; the [3D Viewer](../../editors/3d-viewer.md) that draws it; 3D files in the File Browser; [Blender's jobs](files.md#blenders-jobs); [Generate Geometry](../../ai/models/sound-and-3d.md#generating-geometry), where TripoSG makes a shape from a picture; [Blender's mesh primitives and Points](making-geometry.md#primitives); [transforms, joining and instances](making-geometry.md#transforms); [points and instancing](making-geometry.md#points-and-instancing); [attributes](attributes-and-shading.md#attributes); [booleans](attributes-and-shading.md#booleans); [shading](attributes-and-shading.md#shading); Selection and per-element inputs as [fields](../../graph/fields.md), with attributes moved between domains as Blender moves them; field outputs, Capture Attribute and Evaluate on Domain; [sampling](../../graph/fields.md#sampling); and materials as a value, saved and read with glTF and USD.

Geometry is a 3D shape that nodes make, read, change and save. JIG's geometry is Blender's: a mesh of points, edges, faces and corners, and instances that place other geometries. Space is Blender's too, with Z up.

The Geometry menu's nodes (`nodes/geometry/`) work over `engine/jig/geometry/` and the `load_geometry`, `geometry_info` and `save_geometry` operations (`operations/geometry.py`). JIG's own code reads and writes glTF and OBJ, in NumPy. USD is read and written by Pixar's own library, `usd-core` (`geometry/usd_read.py`, `usd_write.py`), because no other code composes a stage the way USD does.

A geometry can be seen in a Preview, which gives its counts, and in the [3D Viewer](../../editors/3d-viewer.md), which draws it.

## Its pages

- [The geometry value](the-value.md): what a geometry holds, how it's passed from node to node and kept in the cache, Preview, materials on a mesh, and Geometry Info.
- [Reading and saving files](files.md): Load Geometry for glTF, OBJ and USD, Save Geometry, and the jobs Blender itself does for JIG.
- [Making geometry](making-geometry.md): the mesh primitives and Points, transforms, joining, and making points and placing instances on them.
- [Attributes, shading and booleans](attributes-and-shading.md): storing, removing and measuring attributes, smooth and flat faces and their normals, and Mesh Boolean.
- [Departures and open questions](departures.md): where geometry departs from Blender, and why; and what's still open.
