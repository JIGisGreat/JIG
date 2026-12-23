# Making geometry

> Status: Implemented.

This page covers the nodes that make and place geometry: Blender's mesh primitives and Points, the nodes that move, join and realize geometry, and the nodes that make points and place instances on them. Where these depart from Blender, and why, is in [Departures and open questions](departures.md).

Several inputs here are [fields](../../graph/fields.md): a calculation worked out for each element, so each point or instance can have its own value.

## Primitives

Blender's mesh primitives are in 3D's *Mesh › Primitives*, and Points is in *Point*. They're made in NumPy as Blender's nodes make them (`geometry/primitives.py`, `round.py`). Each is centred on the origin, Z up, with its faces anticlockwise seen from outside. Each has Blender's sockets, defaults and counts: a UV Sphere's defaults give 482 points and 512 faces, as Blender's spreadsheet has them.

| Node | Makes | Its UVs |
|---|---|---|
| **Cube** (Size, Vertices X, Y, Z → Mesh, UV Map) | A box of quads, each side a grid of its axes' vertices. With one vertex on one axis it's a grid, on two a line, on three a point | A cross: the sides around in a row, the top and bottom above and below the front |
| **Grid** (Size X, Size Y, Vertices X, Y → Mesh, UV Map) | A plane of quads facing +Z | The unit square |
| **UV Sphere** (Segments, Rings, Radius → Mesh, UV Map) | Rings of quads between a point at each pole | A map of the world, the north pole along the top |
| **Ico Sphere** (Radius, Subdivisions → Mesh, UV Map) | An icosahedron, each triangle made four for each subdivision past the first | By longitude and latitude, with a triangle across the seam kept whole |
| **Cylinder** (Vertices, Side Segments, Fill Segments, Radius, Depth, Fill Type → Mesh, UV Map, Top, Side, Bottom) | Rings around Z. Each end is an n-gon, triangles about a centre point, or open | The side along the bottom half, the top in a circle on the left above it, the bottom on the right |
| **Cone** (as Cylinder, with Radius Top and Radius Bottom) | A cylinder with a radius at each end. A radius of 0 is a point; both 0 make a line | As Cylinder's |
| **Mesh Line** (Mode, Count Mode, Count, Resolution, Start Location, Offset) | Points joined in a line: each Offset from the last, or from Start Location to End Location, Count of them or Resolution apart | None |
| **Mesh Circle** (Vertices, Radius, Fill Type) | A ring of edges, filled by an n-gon or a fan of triangles, or not filled | None |
| **Points** (Count, Position, Radius) | Loose points, each with its `radius`. Position and Radius are each point's own where they're [fields](../../graph/fields.md) | None |

- **UVs** are the `UVMap` corner attribute, as glTF's are named, so a texture finds them and Save Geometry writes them. **UV Map** gives them as a [field](../../graph/fields.md#field-outputs) too: a Vector whose Z is 0, as Blender's.
- **Top, Side and Bottom** are Cylinder's and Cone's Boolean fields, as Blender's. Top and Bottom are each end's faces, or its points where it has none (a tip, or an end left open). Side is the side's faces.
- **Faces are flat**, their `sharp_face` on, as Blender's primitives are. A UV Sphere is drawn faceted until Set Shade Smooth makes it smooth ([shading](attributes-and-shading.md#shading)).
- **Values Blender refuses** fail the node with the reason (*Vertices X is at least 1*), since a linked value can be under a socket's minimum. A shape of more than 16,777,216 points is refused too, since a value linked in that large is surely a mistake.

## Transforms

These are Blender's nodes that move, join and realize geometry, made in NumPy (`geometry/transform.py`, `join.py`). Transform Geometry, Join Geometry, Bounding Box and Set Position are in 3D's *Geometry › Operations* and *Geometry › Write*. Realize Instances and Translate, Rotate and Scale Instances are in *Instances*.

A rotation is Euler XYZ in degrees, as Blender shows one: X's turn, then Y's, then Z's, each about the world's axis.

| Node | Does |
|---|---|
| **Transform Geometry** (Geometry, Translation, Rotation, Scale) | Scales, turns, then moves the mesh's points about the origin, turning its normals with them. Each instance is placed anew, and what it places is left as it is |
| **Join Geometry** (Geometry, any number of links) | Makes every geometry linked in, in its links' order, one: their meshes one mesh and their instances one list ([joining](#joining)) |
| **Bounding Box** (Geometry, Use Radius → Bounding Box, Min, Max) | The box around the geometry along its axes, as a mesh of eight points and six quads, and its corners. Instances count where they place what they place. Use Radius counts a point's `radius` |
| **Set Position** (Geometry, Selection, Position, Offset) | Puts every point and every instance Selection picks at Position, then moves it by Offset. When nothing's linked to Position it's where the element is, as Blender's implicit field |
| **Realize Instances** (Geometry, Selection, Realize All, Depth) | Copies every placed mesh of the instances Selection picks into one mesh, where it's placed. Without Realize All, it realizes Depth levels under the top one too, and keeps those under them as instances. All three inputs are each top-level instance's own |
| **Translate Instances** (Instances, Selection, Translation, Local) | Moves each instance, along its own axes when Local is on |
| **Rotate Instances** (Instances, Selection, Rotation, Pivot Point, Local) | Turns each instance about Pivot Point. When Local is on (the default), it turns about the instance's own axes, with the pivot in its own space |
| **Scale Instances** (Instances, Selection, Scale, Centre, Local) | Scales each instance about Centre. When Local is on (the default), it scales along the instance's own axes |

- **Selection and per-element inputs** are Blender's [fields](../../graph/fields.md), worked out on a mesh's points and on the geometry's own instances. An unlinked Selection picks every one. A value that isn't a field is one value for all, done at once as before. Transform Geometry's inputs and Join Geometry's take one value, as Blender's do.
- **A node that changes nothing** gives back the value it was given, so a Live run's unchanged Transform Geometry keeps nothing new.
- **Realizing at scale** copies a mesh once for all its placings, in NumPy: a cube placed 100,000 times is realized in about 0.14 s. A result of more than 16,777,216 points is refused, as a primitive's is.

### Joining

Join Geometry and Realize Instances put meshes together as Blender's do (`join.py`):

- **Each part's attributes are kept.** An attribute one part has and another hasn't is zero in the other's part. Normals are the exception: a part without them is given [Blender's](attributes-and-shading.md#shading).
- **A name in different domains** is moved to the domain Blender ranks highest: a corner's, then a point's, an edge's, then a face's. This is how Blender moves any attribute (`domains.py`):
  - a point's or a face's value is given to its corners;
  - the rest take the mean of what each element touches: an edge's points, a face's corners or edges, a corner's two edges, a point's edges, faces or corners, an edge's faces, or the corners at an edge's ends.
- **A Boolean is moved by Blender's rules** instead. A face, an edge or a corner is true when all the elements it's made of are. A point is true when all its corners are. A point or an edge touching others is true when any of them is.
- **Different types** are made the most complex, as Blender does: Boolean, then Integer, Float, the widest vector. A Byte Colour is made a Colour, its alpha 1.
- **Materials** become one list, each material once, and a face's `material_index` is remapped. A part with none is given an empty slot, as Blender joins a mesh with no materials.
- **Instances** join as one list, each placed geometry kept once.
- **Realized, an instance's attributes** are given to the points of what it places. The nearest instance's come first, and a mesh's own before any.

## Points and instancing

These are Blender's nodes that make points and place instances on them (`geometry/scatter.py`, `points.py`). Distribute Points on Faces is in 3D's *Point*, Mesh to Points in *Mesh › Operations*, and Instance on Points in *Instances*.

Each changes every geometry its input reaches: its own, and each one its instances place, as Blender's change every geometry in a set. Points are a mesh's loose points, each with its `radius`.

| Node | Does |
|---|---|
| **Distribute Points on Faces** (Mesh, Selection, Distance Min, Density Max, Density, Density Factor, Seed, Distribute Method → Points, Normal, Rotation) | **Random** spreads points over the faces, Density to a unit of area. **Poisson Disk** spreads Density Max of them, takes away those nearer than Distance Min to one kept, then all but Density Factor of the rest. Normal and Rotation are fields of which way each point's triangle faces. Rotation is the turn from Z to it, which Instance on Points takes, with Y kept up as Blender's |
| **Mesh to Points** (Mesh, Selection, Position, Radius, Mode → Points) | A point at each vertex, edge's middle, face's centre or corner Selection picks, as Mode says. It's at Position when one's linked, as Blender's implicit field |
| **Instance on Points** (Points, Selection, Instance, Pick Instance, Instance Index, Rotation, Scale → Instances) | An instance of Instance at each point Selection picks, turned and scaled. **Pick Instance** places one of Instance's own instances at each point instead, chosen by Instance Index and wrapped round. Instance Index is each point's `id`, or its index, when nothing's linked. The picked instance's own placing goes under the point's |

- **Spreading** cuts each face into triangles, a fan from its first corner. Each triangle gets its area times the density in points, the fraction left to chance. Every random number is a hash of the seed, the triangle and the point's place in it. So changing one face leaves the other faces' points where they were, as Blender's does. Each point has a stable `id`, Blender's `radius` of 0.05, and the mesh's point, corner and face attributes interpolated where it lies. An edge's attributes aren't, as in Blender.
- **Poisson Disk** keeps the first of any two points that are too near, as Blender's does. First means by a random order rather than the triangles' order. That finds the same spacing in a few rounds of NumPy: 100,000 points thinned in about 0.3 s, 1.25 million in about 4 s.
- **A point's attributes** go with what's made of it. Mesh to Points moves the mesh's attributes to the domain Mode names ([joining](#joining)'s way). Instance on Points gives each instance its point's attributes, except `position` and `radius`.
- **Fields** are worked out where Blender's are:
  - Instance on Points' Selection, Instance Index, Rotation and Scale on the points;
  - Mesh to Points' Selection, Position and Radius on the elements Mode names;
  - Distribute Points on Faces' Selection, Density and Density Factor on the face corners. A triangle's density is the mean of its corners'. A Poisson point's factor is theirs where it lies, and 0 where Selection leaves a corner out.
- **Too many** points or instances, past 16,777,216, are refused. Distribute Points on Faces refuses before it spreads them.
