# The geometry value

> Status: Implemented.

This page covers what a geometry is: what it holds, how it goes from node to node, where it's kept, how a Preview shows it, the materials on a mesh, and the Geometry Info node that describes one. Where these depart from Blender, and why, is in [Departures and open questions](departures.md).

## The value

**Geometry** is a socket type (`geometry`, in Blender's green). Its value is Blender's Geometry: a mesh and instances (`geometry/model.py`).

- **A mesh** has four domains, as Blender keeps them. Each domain has attributes by name:
  - points, with their `position` among their attributes;
  - edges, each between two points;
  - faces, each with its corners in order;
  - corners, each naming its point.

  A face may have any number of corners. A mesh may have loose edges and loose points, with no faces.
- **An attribute** is a row with a value for each of a domain's elements. Its type is one of Blender's: Float, Integer, Boolean, 2D Vector, Vector, Colour (four floats) or Byte Colour. A face's `material_index` picks its slot in the mesh's materials.
- **Instances** place other geometries. Each has its transform and a name. A file's parts are instances, so they stay apart in one geometry, with the names the file gave them. A mesh placed twice is kept once. Instances nest as deep as they're made, and everything that walks them uses a stack.
- **Space** is Blender's, with Z up. glTF and OBJ have Y up, so reading one turns it as Blender's importers do (y becomes z, and z becomes -y), and writing turns it back. A texture's V is turned over too, because glTF's runs down.

From node to node, the value is an object: the geometry's reference, `geometry:<id>`, and its counts.

```json
{"geometry": "geometry:3f9c0a1b2d4e5f60", "points": 24, "edges": 31, "faces": 12, "corners": 36, "instances": 2}
```

The counts are what Realize Instances would make: every instance's points, edges, faces and corners are counted. `instances` counts the geometry's own instances.

**Where it's kept.** The geometry itself is a file in the cache's `geometry/` folder, in JIG's own format: a header, then the arrays as NumPy lays them out, so reading one copies nothing. It's named by its content, as images are. It's kept while something names it, and swept an hour after nothing does ([graph/images/image-values.md](../../graph/images/image-values.md#kept-while-used)). A reference the cache has let go is an error that says to run the node that made it again.

**A 3D file's path is geometry too**, read where it's used, as a path is an image. A String or a path output can link into a Geometry input. A model can give the object a node gave it, its reference alone, or a path.

**In a Repeat zone**, a geometry is carried from pass to pass and built up, as Blender's is. What a pass makes that nothing names is deleted as the zone moves on ([graph/zones/how-zones-run.md](../../graph/zones/how-zones-run.md#what-a-pass-makes)).

## Preview

A Preview shows a geometry's counts: its points, edges, faces, corners and instances, as Blender's socket inspection lists them. Right-clicking it opens the geometry in a [3D Viewer](../../editors/3d-viewer.md), which can follow the geometry Previews show. A node's folded preview gives its points and faces in a line.

## Materials

A mesh's materials are Materials: MaterialX documents kept on the mesh by slot. A face's `material_index` names its slot ([materials.md](../materials.md#materials-on-geometry)).

- **glTF's and OBJ's** are read as documents of MaterialX's glTF PBR node, with their factors, `KHR_materials_*` extensions and textures as the file had them. They're written back as they came.
- **USD's** are read as its MaterialX networks are, or its UsdPreviewSurface is made glTF's.
- **Set Material** puts one on the faces its Selection picks.

Each image a document names is `image:<id>`. The pictures (PNG, JPEG, WebP, KTX2, AVIF) are kept with the geometry, each once, so a geometry holds all it needs.

## Geometry Info

**Geometry Info** (Geometry → Points, Edges, Faces, Corners, Instances, Min, Max, Attributes, Parts) says what a geometry is:

- **Points, Edges, Faces and Corners**, as Realize Instances would make them, and **Instances**, the geometry's own, as Domain Size counts them.
- **Min and Max**, the box around it, Z up. An instance counts as the box around its own box, placed.
- **Attributes**: each one's name, domain (`point`, `edge`, `face`, `corner`, `instance`) and type (`float`, `integer`, `boolean`, `vector_2d`, `vector`, `colour`, `byte_colour`), each listed once.
- **Parts**: each instance's name, as its file named it.
