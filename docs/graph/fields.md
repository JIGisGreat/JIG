# Fields

> Status: **Implemented**: [the value](#the-value), [where it's worked out](#where-its-worked-out), the field inputs, the math nodes on fields, Set Position's and Store Named Attribute's inputs, [socket shapes](#socket-shapes), [Selection](#selection) and the other geometry nodes' per-element inputs, [field outputs](#field-outputs), [Capture Attribute and Evaluate on Domain](#capture-attribute-and-evaluate-on-domain), [sampling](#sampling), [fields into materials](#fields-into-materials) with Mix and the colour nodes, and [textures on geometry](#textures-on-geometry).

A field is Blender's idea: a value that describes a calculation rather than holding a result. The node it's given to works it out for each element of a geometry. Linked from Position through a Math node into Set Position's Offset, a field moves each point by its own amount. Fields are described the way a material's inputs are, so one description serves geometry and materials ([nodes/materials.md](../nodes/materials.md#what-a-node-gives)).

## The value

A field is a shader value, a node graph as MaterialX's own documents hold one: its nodes by id, each its definition by name and its inputs, and the output read, `{"nodes": {id: {"nodedef", "inputs"}}, "nodename", "output"}`, each input a constant or a link to another node's output, `{"nodename", "output"}` (`engine/jig/materials/value_graph.py`, `engine/jig/fields/value.py`). Its leaves are constants or what's read from the geometry: MaterialX's own `position`, `normal` and `geompropvalue` (a named attribute), and JIG's `JIG_index_integer`, `JIG_id_integer`, `JIG_exists_boolean` and `JIG_evaluate_on_domain_*`, which a material can't take.

- **An operation MaterialX has with Blender's meaning** is its node: Add is `ND_add_float`, Cross Product `ND_crossproduct_vector3`.
- **One it hasn't, or has another way,** is the standard nodes that make Blender's: a division by zero 0 is an `ifequal` around a `divide`, Truncated Modulo is `fmod`'s nodes, Round is `floor` of the value plus a half. Integer Math works in floats, as MaterialX adds and subtracts integers alone; Greatest Common Divisor and Least Common Multiple are JIG's own.
- **A link that converts** puts a field through MaterialX's Convert where it converts as JIG does (an Integer into a Float), or the nodes that do (a Vector into a Float, its components' mean; a Float into an Integer, cut toward zero).
- **Each node once.** A node used more than once (Divide tests B, Mix's Overlay reads A three times) is one node linked twice, so a field grows by the nodes each operation adds: twenty Overlays in a row are about 420 nodes, worked out on a million points in 1.7 s. The evaluator, the document writer and what Set Material stores read each node once.
- **Its id is what it is**, made from its definition and inputs, each link by its node's id, so two fields' nodes are merged by putting them together, the same node made twice is one, and the same calculation is the same JSON.
- **It's JSON**, so the cache keys a node given one as it keys any value, and a Preview of one shows it. A material value's stored fields kept as the trees JIG made before are read as graphs (`value_graph.from_tree`).

## Where it's worked out

A geometry node that takes a field works it out in NumPy (`fields/evaluate.py`) over the domain it changes, as Blender's field context: Set Position over a mesh's points and over the geometry's own instances, Store Named Attribute over its Domain, the instance nodes over the instances, Distribute Points on Faces over the face corners ([geometry/making-geometry.md](../nodes/geometry/making-geometry.md#points-and-instancing)). Each geometry its input reaches is worked out on its own (`fields/applied.py`, `placed.py`).

- **What it reads** is read in that domain (`fields/context.py`): a point's position, an edge's or face's the middle of its points, an instance's origin; a face's normal its own, a point's or corner's from its faces as the mesh is shaded, an instance's its Z axis; a named attribute moved there from its own domain as [joining](../nodes/geometry/making-geometry.md#joining) moves one, and made the type asked for.
- **ID** is the `id` attribute, which Distribute Points on Faces gives, or the index where there's none.
- **Each node once**, its inputs first, on a stack. A constant is one row for every element, and each operation on whole arrays: a million points moved by a sine of their X along their normals take about 0.4 s.
- **Undefined results are 0**, as Blender's are: the square root of a negative, a logarithm of 0.
- **Random Value** is MaterialX's Random Float, a cell noise of the element's ID and the seed, Bob Jenkins' hash as MaterialX's `mx_noise` writes it, the same numbers its node graph gives.

## Reading the geometry

The Geometry menu's *Read* has Blender's field inputs (`nodes/geometry/field_inputs.py`):

| Node | Gives |
|---|---|
| **Position** | Each element's place |
| **Normal** | Which way each faces, of length 1 |
| **Index** | Each element's place in its domain, from 0 |
| **ID** | Each element's `id`, or its index |
| **Named Attribute** (Name → Attribute, Exists) | The attribute called Name, of its Data Type (Float, Integer, Vector, 2D Vector, Colour, Boolean), 0 where there's none; and whether there is one |

## Nodes that take a field

Math, Clamp, Map Range, Random Value, Vector Math, Combine XYZ, Separate XYZ, Integer Math, Compare, Boolean Math, Switch, Mix and the colour nodes ([nodes/math.md](../nodes/math.md#mix-and-colours)) take a field on their value inputs and give one when one comes in, element by element as they give one value (`fields/scalar_ops.py`, `vector_ops.py`). Given one value, they give one value, as before.

- **Switch** given a field as Switch picks each element's from both routes, so both run. A field picks between numbers, vectors, colours and Booleans; another type is refused.
- **Random Value** has Blender's **ID**: empty, each element's own ID where any input is a field; linked to Index or a field of one's own, that. Given one value, an ID changes the value as a seed does.
- **The geometry nodes** take one where Blender's do: Set Position's Position and Offset, Store Named Attribute's Value, Set Shade Smooth's Shade Smooth, Realize Instances' Realize All and Depth, Translate, Rotate and Scale Instances' values and Local, Instance on Points' Instance Index, Rotation and Scale, Mesh to Points' and Points' Position and Radius, Distribute Points on Faces' Density and Density Factor, Attribute Statistic's Attribute, and Capture Attribute's Value ([geometry/README.md](../nodes/geometry/README.md)). A value that isn't a field is one for all, done at once.

## Selection

Blender's **Selection**, a Boolean field of which elements a node changes, is on Set Position, Set Shade Smooth, Set Material, Store Named Attribute, Attribute Statistic, Realize Instances, Translate, Rotate and Scale Instances, Instance on Points, Mesh to Points and Distribute Points on Faces, after the geometry, as Blender's. Unlinked it picks every element, its value hidden; linked to a Compare of Index, say, only some.

- **What it leaves out stays as it was:** a point where it was, a face's material and shading, an attribute's value in its domain (0 where it had none); Realize Instances keeps them as instances, and Attribute Statistic leaves them out of its sums.
- **Where nothing it makes** has an element left out (Mesh to Points, Instance on Points), there's simply none.

## Field outputs

A node that works something out as it makes or changes a geometry gives it as a field, as Blender's do: a primitive's **UV Map** and Cylinder's and Cone's **Top**, **Side** and **Bottom** ([geometry/making-geometry.md](../nodes/geometry/making-geometry.md#primitives)), Distribute Points on Faces' **Normal** and **Rotation**, Mesh Boolean's **Intersecting Edges**, and Capture Attribute's **Attribute**.

- **What it reads** is kept on the geometry the node gives, as Blender's anonymous attributes are (`fields/captured.py`): an attribute named for the node and the output, so it's the same each run and two nodes' never meet. A geometry node given the field reads it as a Named Attribute's, moved to the domain it works on; a geometry that hasn't it (one that never came through the node) gives 0.
- **Only when something uses the output** is it kept: unlinked, the node makes its geometry as before, and Capture Attribute passes its own on as it came.
- **It goes with the geometry** as any attribute does, through joining, instancing, points made of it and booleans, and is never listed (Geometry Info, the 3D Viewer), matched by Remove Named Attribute's wildcard, or written by Save Geometry.

## Capture Attribute and Evaluate on Domain

Two nodes change where a field is worked out (`nodes/geometry/captured.py`), Capture Attribute in 3D's *Attribute*, Evaluate on Domain in Logic's *Field*, as Blender's. Each has a **Data Type** property, Store Named Attribute's types.

| Node | Does |
|---|---|
| **Capture Attribute** (Geometry, Value, Domain → Geometry, Attribute) | Value worked out on each element of Domain of the geometry as it is here, and kept with it: Attribute gives what each element had after the geometry changes. A point's Position captured before Set Position moves it is where it was. It's kept on the mesh and every mesh its instances place, or on the geometry's own instances |
| **Evaluate on Domain** (Value, Domain → Value) | Value worked out on each element of Domain, then moved to the domain of the node it reaches as an attribute is: a face's value read on its points, each point the mean of its faces'. Between a mesh's domains and instances it's 0, and one value stays one value |

## Sampling

Eight nodes read a field somewhere other than the element it's worked out on, as Blender's: on other elements of the same geometry, in Logic's *Field*, or on another geometry, in 3D's *Geometry › Sample* and *Mesh › Sample* (`nodes/geometry/sample.py`, `surface_sample.py`). Each with a Value has a **Data Type** property, Store Named Attribute's types (Accumulate Field's Float, Integer and Vector).

| Node | Does |
|---|---|
| **Evaluate at Index** (Value, Index, Domain → Value) | Value worked out on Domain, each element given the one at its Index: Index plus 1 reads the next. 0 past either end |
| **Accumulate Field** (Value, Group ID, Domain → Leading, Trailing, Total) | Value added up over Domain in order: each element's running total with it and without it, and the whole, each Group ID's on its own |
| **Sample Index** (Geometry, Value, Index, Domain, Clamp → Value) | Value worked out on Domain of Geometry, read at Index; 0 past either end, or that end with Clamp. With one Index, one value, which goes where one value goes |
| **Sample Nearest** (Geometry, Domain, Sample Position → Index) | The index of Geometry's point, edge, face or face corner nearest each Sample Position; a corner the one of the nearest face whose point is nearest |
| **Geometry Proximity** (Geometry, Group ID, Sample Position, Sample Group ID, Target Element → Position, Distance, Is Valid) | The closest place on Geometry's points, edges or faces, and how far it is, among those whose Group ID is Sample Group ID |
| **Raycast** (Target Geometry, Attribute, Interpolation, Source Position, Ray Direction, Ray Length → Is Hit, Hit Position, Hit Normal, Hit Distance, Attribute) | A ray from each Source Position and where it first hits a face from either side: the hit triangle's normal, and Attribute there, mixed from its corners or its nearest corner's. A miss gives 0, its Hit Distance Ray Length |
| **Sample Nearest Surface** (Mesh, Value, Group ID, Sample Position, Sample Group ID → Value, Is Valid) | Value at the closest place on Mesh's faces of the same group, mixed from the corners of the triangle it's on |
| **Sample UV Surface** (Mesh, Value, Source UV Map, Sample UV → Value, Is Valid) | Value at the place whose Source UV Map is Sample UV, mixed from its triangle's corners. Not valid where no triangle has it, or two that overlap do |

- **The geometry goes in the field** by reference (`geometry:<id>`, a 3D file's kept in the cache first), and the node it reaches reads it once a run, with what's made to search it (`fields/sources.py`). Sample Position and Source Position are each element's own place unlinked; Value, Group ID and the UV Map are worked out on the geometry sampled, so they never make an output a field (`Input(…, field_on=…)`, Blender's `field_on`).
- **Only the mesh is searched,** and Sample Index's Instance domain its own instances: realize instances first, as in Blender. A mesh's faces are their triangles, fanned from each face's first corner; a value mixed on one is worked out on the face corners, an integer rounded and a Boolean true from a half, as Blender mixes them.
- **How it's found** (`geometry/nearest.py`, `uv_lookup.py`): points with SciPy's KD-tree; edges and triangles with a linear BVH, its boxes of triangles turned to face the way they do, places going down it in batches of at most 65,536 boxes, pruned by the nearest found; UVs by a grid over the UV map. Of two as near, the lower index. A million places near a 261,000-triangle sphere: Sample Nearest's points 0.25 s, its faces, Geometry Proximity and Sample Nearest Surface about 4 s (16 s far off, 35 to 70 s inside it, where every triangle is about as near), Sample UV Surface 1.1 s, each in under a gigabyte; Sample Index, Evaluate at Index and Accumulate Field under 0.1 s.
- **Searching faces and edges can be slow.** Places near the surface are quick to find, but places far from a big mesh, or inside it, are each about as near many triangles, so far more of them are looked at: a million places in a 261,000-triangle sphere take half a minute or more. Sample Nearest, Geometry Proximity and Sample Nearest Surface say so in their descriptions. Rays don't have this cost.
- **Rays are cast by Intel's Embree** (`geometry/embree_rays.py`), through `embreex` (BSD-2-Clause; Embree is Apache-2.0), in single precision: each hit is worked out again in double for its triangle, and a ray whose hit is near an edge of it or near its start is cast again by JIG's own search, so the hits are the same, but where triangles overlap within single precision's rounding. Its triangles are a hair larger in Embree's scene, so a ray at an edge isn't missed. `embreex` has no wheel for Linux on arm64, where JIG's own search casts every ray (`raycast.py`): a grid of cells walked by each ray, leaping empty ones, made coarser where large triangles overlap, a crowded cell's tried a share at a time. A million rays at that sphere: 0.3 s (0.1 s once the few cast again have their grid), 2.2 s by JIG's own.

## Fields into materials

A field linked into a material's input is written as the nodes it is, as MaterialX's own ([nodes/materials.md](../nodes/materials.md#merged-with-jigs-nodes)): Position and Normal MaterialX's `position` and `normal`, a Named Attribute its `geompropvalue`, Math its math. What a material can't read, JIG's own (Index, ID, Evaluate on Domain, the sampling nodes) and an anonymous attribute a field output keeps, is stored on the geometry (`fields/into_material.py`):

- **Surface Material** writes each such part of a field as a `geompropvalue` of an attribute named for what it is (`field_` and a hash), the same field the same name, and its Material value carries the field for each.
- **Set Material** works each out on the points of every mesh it's given, sampling included, and stores it there under its name, so the material reads it, the 3D Viewer's Material Preview draws it, and Save Geometry writes it as any attribute. A material given only by its reference or a `.mtlx` file reads 0 there.

## Textures on geometry

MaterialX's patterns and images are fields too: a Noise 3D, Checkerboard or Image linked into Set Position's Offset or Store Named Attribute's Value is worked out on each element, giving what Material Preview draws there (`fields/pattern_eval.py`, `image_eval.py`).

- **As MaterialX's GLSL writes them.** Its hash, cell, Perlin, fractal and Worley noise are its `mx_noise.glsl` in NumPy, its 32-bit unsigned arithmetic NumPy's (`fields/noise.py`, `worley.py`); ramps, splits, the compositing nodes, Rotate, Remap and the rest their own GLSL.
- **Node graphs.** What MaterialX defines as a graph of its other nodes (Grid, Hexagon, Tiled Circles, Unified Noise, Ramp, Tiled Image, Triplanar Projection, a colour variant of a noise) is its graph's nodes, read from its libraries (`materials/graphs.py`, `fields/expanded.py`). A conditional between constants, as a switch on Unified Noise's Type is, works out only the input it picks.
- **What an input reads when it's left out**, MaterialX's `defaultgeomprop`, is given it: a pattern's Texture Coordinates read the `UVMap` attribute (its index's `UVMap.001`…), a noise's Position the element's, Geometry Colour `Colour`. Object and world space are the geometry's own, as it has only one.
- **Images** are read into the cache by the node that names them, so its reference changes when the file does and what's worked out from it with it, as Load Image's does; each is read once a run, sampled at each element's coordinates as a GPU's sampler does: V up from the picture's bottom row, Closest the nearest pixel and Linear (and Cubic, as a GPU has none) the four nearest blended, with MaterialX's Periodic, Clamp, Mirror and Constant, whose Default is given outside the picture. A colour's picture is blended as stored and made linear after, as MaterialX's colour management does. Hex Tiled Image is Mikkelsen's hex tiling, as its GLSL is.
- **What only a material can use** is refused, named, as the field is worked out: what needs the pixels around it (Bump, Normal Map, Height to Normal, Hex Tiled Normal Map), what a renderer alone has (Tangent, Bitangent, View Direction, Time, Frame), the matrices, and Flake, which needs a tangent.
- **Material Preview draws the same.** The document the 3D Viewer is given reads the mesh's space Z up, and has MaterialX's graphs in it, which three's loader draws where it has no node of its own ([3d-viewer.md](../editors/3d-viewer.md#shading)). The browser suite draws each pattern at a sphere's corners and compares it with what the engine stored there (`e2e/textures.spec.ts`); all agree but Hex Tiled Image, which three lays out with V turned over and blends made linear.
- **At a million points**, a Noise 3D takes about 0.3 s, a Fractal 3D 0.7 s, a Checkerboard 0.1 s, an Image 0.4 s, a Worley Noise 3D 2.2 s (27 cells each) and a Hex Tiled Image 1.8 s.

## Where a field goes

A field goes only where it can be worked out: into an input that takes one. The engine works out which outputs give one as it compiles (`compiler/fields.py`), as Blender infers its sockets' shapes:

- **An output is a field** when it's always one (Position, Index) or when one of its node's inputs that take one is given one (Math).
- **A field into an input that takes one value** (Transform Geometry's Translation, a Group Output, a zone's items) is refused when the workflow compiles, naming the node and the input, so a run never starts with one. A zone's body may use a field from outside it; what a pass gives on can't be one.
- **Groups are looked through,** as the plan is flat: a field passes into a group instance and out again where the nodes inside take it.
- **An input whose type a property gives** takes one only at a type a field can be: a Switch of numbers, vectors, colours or Booleans takes one, a Switch of Text or Images doesn't, and draws its sockets as circles.
- **A muted node passes a field on** as it passes any value, to the output its input goes through ([model.md](model.md#node-display)), in the editor's drawing as in the run.

## Socket shapes

The editor draws sockets as Blender does (`src/lib/graph/fields.ts`, the engine's rule worked out from the links of the group shown):

- **A diamond** for an output that's a field and an input given one.
- **A diamond with a dot** for an input that takes a field but hasn't one, and an output that would be a field if one came in.
- **A circle** for the rest, one value only.
- **A link that gives a field to an input that takes one value is red,** as one out of a zone's body is.

The editor looks no further than the group shown: a group instance's outputs are drawn as one value and its inputs as taking anything, where the engine looks through it.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| What a field is | A function of its own, in C++ | MaterialX's node definitions, the description a material's inputs are | One description serves geometry and materials, and what's written into a material is what was worked out on the geometry |
| A field into a material | Not possible: geometry nodes' fields reach a shader only as an attribute stored and read by name | Linked into a material's input; what a material can't read stored by Set Material as an attribute named for it | One graph holds both, and the attribute is what Blender's user would store by hand |
| Random Value without fields | Always a field, by ID | One value unless something given to it is a field, ID empty | Random Value is used for numbers everywhere in JIG, not only on geometry; its value outside geometry stays as it was |
| Random Value's numbers | Blender's hash of ID and seed | MaterialX's Random Float, its cell noise's hash | The same numbers in a material as on the geometry |
| Compare's Equal on a field | Within Epsilon | Exactly, as Compare's one value is | Compare has no Epsilon in JIG yet |
| Zones' items | A Repeat zone carries a field | Refused | What a pass gives is one value; a field there waits for a need |
| Textures | Blender's own, Noise, Voronoi and the rest, on geometry and in shaders alike | MaterialX's, on geometry as in materials | One description serves both, and JIG's materials are MaterialX |
| A split's edge on geometry | Blender has no split | Sharp, where a material blurs it over a pixel (`mx_aastep`) | An element has no pixels around it |
| Capture Attribute's values | A list of items, each a Value and its Attribute | One Value, its Data Type a property | JIG's item lists don't yet pair an input with an output on one node; one value covers the use until a need |
| Capture Attribute's and Evaluate on Domain's Domain | A property in the node's header | A menu socket | As Store Named Attribute's |
| An anonymous attribute's life | Freed when no field that reads it is left | Kept only when its output is linked, then carried with the geometry until it's saved or listed, left out of both | A run is pulled from its outputs, so what's linked is what's used; carrying it costs only memory, which a run lets go |
| The sampling nodes' menus | Properties in the node's header | Menu sockets | As Store Named Attribute's Domain |
| Sample Index and Sample Nearest on point clouds and curves | Read them as well as meshes | A mesh's points | JIG keeps points as a mesh's, and has no curves yet |
| Accumulate Field's Transform | A type of its own | Float, Integer and Vector | JIG has no matrix socket yet |
| Searching | Its BVH trees, in C++ | Embree for rays, NumPy and SciPy's KD-tree for nearness | No compiled code of JIG's own; `embreex` binds no point query of Embree's, so nearness is several times slower than Blender's, the same answers |
| Sockets' shapes inside a group instance | Inferred through the group | Its outputs drawn as one value, its inputs as taking anything; the engine looks through it | Drawing works on the group shown; what runs is checked whole |
