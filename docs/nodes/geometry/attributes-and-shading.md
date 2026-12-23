# Attributes, shading and booleans

> Status: Implemented.

This page covers the nodes that work on a mesh's data and surface: storing, removing and measuring attributes; which faces are drawn smooth or flat, and the normals JIG gives a mesh without its own; and Mesh Boolean, which cuts and combines solid meshes. Where these depart from Blender, and why, is in [Departures and open questions](departures.md).

## Attributes

These are Blender's attribute nodes, in 3D's *Attribute* (`geometry/named.py`). A stored Value, Selection, and Attribute Statistic's Attribute may be [fields](../../graph/fields.md), each element's own, worked out on Domain.

Two attribute nodes are covered elsewhere. Named Attribute, which reads one as a field, is in *Read* with the other field inputs ([fields](../../graph/fields.md#reading-the-geometry)). Capture Attribute, which keeps one as the geometry changes, is in [fields](../../graph/fields.md#capture-attribute-and-evaluate-on-domain).

| Node | Does |
|---|---|
| **Store Named Attribute** (Geometry, Selection, Name, Value, Domain → Geometry) | Stores Value, or a field's value on each element, by Name on every element of Domain that Selection picks. The others keep what they had there, or are given 0. It replaces an attribute of that name in any domain. Its **Data Type** property (Float, Integer, Vector, 2D Vector, Colour or Boolean) is Value's type. An empty Name changes nothing |
| **Remove Named Attribute** (Geometry, Pattern Mode, Name → Geometry) | Takes away the attribute called Name. **Wildcard** takes away every one that fits Name, whose one `*` stands for any text. A name nothing has passes the geometry on as it came |
| **Attribute Statistic** (Geometry, Selection, Attribute, Domain → Mean, Median, Sum, Min, Max, Range, Standard Deviation, Variance) | Measures Attribute, a field such as a Named Attribute's, over the elements of Domain that Selection picks. Its **Data Type** property is Float or Vector; a Vector gives each axis's. The variance is the population's, as Blender's. No elements give 0 |
| **Domain Size** (Geometry → Point Count, Edge Count, Face Count, Face Corner Count, or Instance Count) | How many elements the geometry's own mesh has, or how many instances, as its **Component** property (Mesh or Instances) says |

- **Where they reach**, as Blender's do:
  - a mesh's domains are stored on, and attributes removed from, every geometry the input reaches: its own and each one its instances place;
  - the Instance domain is stored on the geometry's own instances;
  - Attribute Statistic and Domain Size read only the geometry's own mesh and instances, and don't realize those its instances place. Geometry Info counts everything.
- **Values move between domains and types** as [joining](making-geometry.md#joining)'s do. A point attribute read on faces is the mean of each face's points. A Vector made a Float is its mean, a Colour made a Float its brightness, and a Float made a Vector is repeated. An attribute a geometry hasn't is 0 on each element, as Blender reads a missing one. A Colour is stored as its four channels from 0 to 1, as Colour's link into a vector.
- **Built-ins keep their kind.** `position` is a point's Vector and `material_index` a face's Integer; storing either as anything else is refused. `position` can't be removed, and a wildcard passes over it.

## Shading

A face is drawn smooth unless its `sharp_face` attribute is on. An edge creases smooth faces where its `sharp_edge` is on. This is as in Blender, so a mesh without either attribute is smooth. Blender's primitives, a glTF primitive without normals, and an OBJ face outside a smoothing group are flat.

**Set Shade Smooth** (Geometry, Selection, Shade Smooth, Domain → Geometry) is in 3D's *Mesh › Write*. It makes every face Selection picks smooth or sharp; with Domain set to Edge, every edge. It works on the mesh and on each mesh its instances place, each element by its own Shade Smooth where that's a field. When none are left sharp it removes the attribute, as Blender's leaves none where all are smooth. When it would change nothing, it gives back the value it was given, as the [transforms](making-geometry.md#transforms) do.

**Normals.** A mesh's own normals (`custom_normal`, read from a file) are drawn as they are. A mesh without its own is given Blender's by the 3D Viewer and Save Geometry (`geometry/normals.py`):

- **No sharp face or edge:** each point's normal is the normals of the faces about it, each weighted by its corner's angle there.
- **Every face sharp:** each face's own normal.
- **Otherwise** each corner's: the faces about its point that it reaches across smooth edges (its fan). An edge counts as sharp beside a sharp face, between faces that turn opposite ways, or with more or fewer than two faces.

Written with its normals, the 3D Viewer's glTF of 100,000 faces takes about 70 ms, and of a million about a second.

## Booleans

**Mesh Boolean** (Mesh 1, Mesh 2 → Mesh, Intersecting Edges) is Blender's, in 3D's *Mesh › Operations*, with Blender 4.5's Manifold solver. It's built on the `manifold3d` library (`geometry/boolean.py`). Its **Operation** property is Intersect, Union or Difference (the default, as Blender's).

| Operation | Keeps |
|---|---|
| **Intersect** | What's inside every mesh linked to Mesh 2 |
| **Union** | What's inside any of them |
| **Difference** | Mesh 1, less what's inside any mesh in Mesh 2. It's the only operation that uses Mesh 1. Nothing comes out when Mesh 1 is empty |

- **Operands:** Mesh 2 takes any number of links. Each geometry's own mesh is one operand. Each mesh its instances place is another, realized where it's placed, as Blender's solver takes them. Each mesh's placings are realized at once, then split, so 10,000 instances are ready in about 0.1 s. Mesh 1's operands are joined into one before it's cut. Loose edges and points are left out.
- **Each must be solid:** closed, with every edge between two faces. Otherwise the node fails, naming Mesh 1 or Mesh 2, because Blender's solver can't cut a mesh that isn't. Only a mesh comes out; its instances are gone, since they're realized.
- **Attributes and materials** are joined first, as [joining](making-geometry.md#joining)'s are, then carried through:
  - a point's and a corner's go through as doubles, so an Integer keeps every value whole. They're interpolated where the cut makes new points. Where operands meet, a new point takes the first operand's values;
  - a face's, its material slot among them, come from the face each new face is part of;
  - an edge's are let go.
- **Intersecting Edges** is a Boolean field of the edges where the operands cut one another: those between faces that came from two of them.
- **Faces:** Manifold cuts in triangles. The triangles of one face are made that face again when their outline is one convex polygon. A face the cut makes concave stays triangles. JIG fills a face with a fan from its first corner (the 3D Viewer and Save Geometry), which a concave face would spill out of.

A union of two 131,072-face UV spheres takes under a second.
