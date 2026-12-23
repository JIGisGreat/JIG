# Departures and open questions

> Status: Implemented.

Geometry copies Blender's Geometry Nodes. The table here lists where it departs from Blender on purpose, and why. The question still open is at the end.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Counts | Socket inspection counts each component's own, instances not realized | Points, edges, faces and corners as realized, beside the geometry's own instances | A model asking how big a file is wants the triangles it will draw |
| Point clouds | A component of their own | A mesh's loose points | One component until a node needs more |
| glTF's node tree | Imported as objects with parents | Each mesh's node an instance placed in the world, the tree not kept | Geometry has no objects; the parts and their names are what nodes use |
| glTF saved | glTF Separate, Embedded or Binary | GLB, or glTF with its data inside it | A save is one file; Separate waits for a need |
| Materials | Principled BSDF node trees | MaterialX documents, glTF's read as glTF PBR | MaterialX is what USD and other renderers read; glTF PBR is MaterialX's own model of glTF's, so a glTF read and saved keeps its materials |
| USD's primvars | Kept by their names (`st`, `displayColor`) | `UVMap`, `Colour` and `custom_normal`, as glTF's are named | One name for each, whichever file it came from, so the viewer and glTF find them |
| USD's shapes | Cube, Sphere and the rest made meshes | Not read | Meshes first; a shape's tessellation waits for a need |
| Primitives' UVs | Only the UV Map field, stored by a Store Named Attribute | The UV Map field, and the `UVMap` attribute too | A texture and Save Geometry find UVs without a node to store them |
| Instance on Points' Pick Instance | A field, each point picking or not | One value for every point | Picking for some points and not others waits for a need |
| Distribute Method and Mode | Properties in the node's header | Menu sockets, Distribute Method last | As the other menus that pick which sockets show |
| Mesh Line's Count and Resolution | One shown, as Mode and Count Mode say | Count always shown, Resolution for Count Mode's Resolution | A socket is hidden by one menu only |
| Rotation | A Rotation socket, a quaternion shown as Euler | A Vector 3D, Euler XYZ in degrees | A rotation type waits for a node that needs more than Euler |
| Transform Geometry's Mode | Components, or a Matrix | Components only | A matrix socket waits for a node that makes one |
| Poisson Disk's order | Points thinned in the triangles' order | In a random order of the points | The same spacing, found in a few rounds of NumPy rather than a loop over every point |
| Store Named Attribute's types | 8-Bit Integer, Byte Colour, Quaternion and 4×4 Matrix too | Float, Integer, Vector, 2D Vector, Colour and Boolean | No socket gives the others yet |
| Domain Size's Component | Mesh, Point Cloud, Curve, Instances, Grease Pencil | Mesh and Instances | Points are a mesh's loose points, and curves aren't JIG's yet |
| Storing or removing a built-in it can't | A warning, the geometry passed on | Refused | A node has no warnings; a mistake said is one a model can fix |
| Store Named Attribute's, Attribute Statistic's and Set Shade Smooth's Domain | A property in the node's header | A menu socket | As the other menus that need no socket of their own |
| Mesh Boolean's solvers | Exact, Float and Manifold | Manifold only | Blender's fastest, and what `manifold3d` is; Exact's and Float's self-intersection and hole tolerance would be JIG's own solver to write |
| Mesh Boolean of a mesh that isn't solid | A warning, an empty mesh | Refused, naming the input | A node has no warnings; a mistake said is one a model can fix |
| A face a boolean makes concave | An n-gon | Its triangles | JIG fills faces with a fan, right only for a convex one |
| USD's materials read | UsdPreviewSurface made a Principled BSDF; MaterialX's networks too, as nodes of its own | MaterialX's networks as they are; UsdPreviewSurface as glTF PBR | A MaterialX network is JIG's material already; glTF PBR is JIG's model of glTF's, which UsdPreviewSurface's inputs are |
| USD's materials written | UsdPreviewSurface, and MaterialX's network of the Principled BSDF with Export MaterialX | Both, the network the material's own document | The network is the material, UsdPreviewSurface what reads USD without MaterialX draws |

## Open questions

- **USD without normals:** read smooth, as `sharp_face` is absent. Whether Blender's USD importer makes such a mesh flat, as its glTF and OBJ importers do, isn't checked yet.
