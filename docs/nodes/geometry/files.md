# Reading and saving files

> Status: Implemented.

This page covers 3D files: reading them with Load Geometry (glTF, OBJ and USD), writing them with Save Geometry, and the three jobs Blender itself does for JIG. Where these depart from Blender, and why, is in [Departures and open questions](departures.md).

## Load Geometry

**Load Geometry** (Path → Geometry) reads a 3D file into the cache, so the run's results don't change when the file does. The file's kind is its extension: `.gltf`, `.glb` (or a GLB by any name), `.obj`, and USD's `.usd`, `.usda`, `.usdc` and `.usdz`.

Each of the file's parts is an instance of its mesh, named as the file names it. So a file always gives instances, as Blender's Import OBJ node does.

**What a file names** is read from beside it:

- **glTF and OBJ:** a glTF's buffers and pictures, and an OBJ's `.mtl` and its maps, are found by paths relative to the file's folder. A glTF's `%20` is read as a space. A path that's absolute, a URL, or one with `..` in it (`../`, `%2E%2E%2F` or `..\` alike), which could lead out of the folder, is refused, as a material's files are ([materials.md](../materials.md)).
- **USD:** a stage's layers are found as USD finds them, absolute paths too, since pipelines write them so.

Either way, a run or an agent can't reach JIG's own files through one, as no node can. A USD layer from among them fails the node before anything read is kept.

### glTF

Load Geometry reads glTF 2.0: `.gltf`, with its data beside it or inside it (`data:` URIs), and `.glb` (`geometry/gltf_read.py`, `gltf_meshes.py`).

- **Each mesh** is a geometry of its primitives. Triangles, strips and fans become faces, lines become loose edges, and points become loose points. Each primitive's material is a slot. A primitive without normals has flat faces (`sharp_face`), as glTF draws it. Primitives that share their attributes share their points, as an exporter writes one mesh's materials.
- **Each node with a mesh** is an instance of that mesh, named by the node. It's placed where the scene's transforms put it: each node's matrix, or its translation, rotation and scale, within its parent's. `EXT_mesh_gpu_instancing`'s instances are instances too. The node tree itself isn't kept. Without a scene, the roots are the nodes that no node has as a child. A file of meshes with no nodes gives each mesh once.
- **Attributes** are named as Blender names them: `position`, `custom_normal`, `tangent`, `UVMap` (`UVMap.001` for TEXCOORD_1), and `Colour` (`Colour.001`; always four floats, white where a primitive has none). An application's own attribute (`_temperature`) loses its underscore. Accessors are read whole: strides, sparse accessors, normalized integers, and `KHR_mesh_quantization`'s.
- **What isn't read:** skins and their joints and weights, morph targets, animations, cameras and lights.
- **Refused:**
  - a file compressed by Draco (`KHR_draco_mesh_compression`) or meshopt (`EXT_meshopt_compression`), with a message to export it without compression. This lasts until a decoder is chosen, which no version plans yet;
  - a file that needs an extension JIG doesn't know;
  - glTF 1.0.

### OBJ

Load Geometry reads OBJ with its `.mtl` (`geometry/obj.py`), as Blender's importer reads them:

- **Each object** (`o`) is a part. Its points are those its faces, lines (`l`) and points (`p`) use. Groups (`g`) don't split it, as Blender's Split by Group is off by default.
- **Texture coordinates and normals** are on the corners (`UVMap`, `custom_normal`), since OBJ gives each corner its own. A colour after a point's position (`v x y z r g b`) is the points' `Colour`.
- **Smoothing:** a face outside a smoothing group is flat, its `sharp_face` on. `s 1` starts a group; `s off` or `s 0` ends one.
- **`usemtl`** gives a face its slot. Each `.mtl` material is made glTF's, and so glTF PBR's, as Blender makes a Principled BSDF of it:
  - Kd is the base colour, and d (or 1 − Tr) its alpha;
  - the roughness comes from Ns (1 − √(Ns/1000)), unless Pr gives it;
  - Pm is the metallic and Ke the emission;
  - map_Kd, map_Ke and norm (or map_Bump) are their textures. A map's options are passed over.

  A map whose picture isn't there is left out, as Blender leaves it.

### USD

Load Geometry reads USD as text (`.usda`), binary (`.usdc`, and `.usd` either way) or packaged (`.usdz`), through `usd-core` (`geometry/usd_read.py`). The stage is opened with its payloads and composed (sublayers, references, payloads, variants, inherits). A layer it names that's missing or isn't USD is refused, naming it, rather than left out as USD would; a file that can't be parsed says where (its line and column). It's read at its start time, as Blender's importer reads it.

- **Each Mesh** is a part: an instance of its mesh, placed where the stage puts it. It's named by the Xform it's the only child of, or else by itself, as Blender names its object. The meshes of one instanced prototype (`instanceable`) are one mesh, kept once.
- **Points** are loose points, their widths halved as `radius`. **BasisCurves** are loose edges along each curve's points. **A PointInstancer** is a part whose instances are its prototypes, each a geometry; its hidden ids are left out.
- **Primvars** are attributes on the domain their interpolation names: constant is on every point, uniform a face's, vertex a point's, and faceVarying a corner's. `st` becomes `UVMap`, `displayColor` with `displayOpacity` becomes `Colour`, `normals` becomes `custom_normal`, and the rest keep their names. A left-handed mesh's faces are turned over.
- **Materials** bound to a mesh, or to its faces by GeomSubsets, are its slots, each material once. Faces nothing binds have an empty slot (`geometry/usd_shade_read.py`).
  - A material's MaterialX network is read as the document it is, its NodeGraphs' nodes in it as theirs. The network is its `outputs:mtlx:surface`, each Shader's `info:id` one of MaterialX's definitions.
  - A material with only a UsdPreviewSurface is made glTF's, and so glTF PBR's, as Blender makes it a Principled BSDF ([materials.md](../materials.md#saving-with-geometry)).
  - Each picture a texture names is read beside the file or inside a `.usdz`, held to the run's reach as the layers are. One that isn't a picture glTF holds is left out.
- **Space:** a Y up stage is turned Z up. Its metres per unit are made metres, as Blender's Apply Unit Conversion Scale does; a stage that doesn't say is in centimetres, as USD has it.
- **What isn't read:** invisible prims and guides, as Blender leaves them; shapes (Cube, Sphere, Cylinder and the rest); subdivision (the cage is read); skeletons and animation.

A mesh of a million quads is read from a `.usdc` in about 0.7 s, and 5,000 parts in about 1.5 s.

## Save Geometry

**Save Geometry** (Geometry, Folder, File, Format, If Exists → Geometry, Path, Folder, File Name) writes a geometry as a file, as the save nodes save ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md)). Format is GLB, glTF with its data inside it, or USD (USDZ, USDC, USDA or USD). Format gives File its extension and replaces a 3D file's: `cube.obj` saved as GLB is `cube.glb`.

Its outputs are the geometry, to go on from, and the file's path, folder and name.

**glTF** is written by `geometry/gltf_write.py`:

- **Each mesh** is a glTF mesh, with a primitive for each material slot its faces use. Faces are made triangles, a fan of them from each face's first corner. glTF keeps every attribute on a point, so a glTF point is made for each corner that differs from the others at its point (a seam's UVs, a face's own attribute). A mesh without normals of its own is given Blender's ([shading](attributes-and-shading.md#shading)). Loose edges are a lines primitive, and loose points a points one.
- **Each instance** is a node with its transform and name, and nested instances are its children. A mesh used twice is written once.
- **The 3D Viewer's glTF** writes a mesh's placings that share a name as one node with `EXT_mesh_gpu_instancing` (`gltf_instancing.py`). The viewer draws that as one instanced mesh. This is done for a mesh of faces alone, with nothing nested in it, where each placing is a translation, rotation and scale without shear. The rest stay nodes of their own, and the node goes where the first placing was. A million instances are written in 1 s this way (5 s as a node each). Saved files keep a node each, since every reader takes them.
- **Attributes** go back to glTF's names. An application's own gets its underscore back, and Integer and Boolean are written as floats. `material_index` becomes the primitives, and `sharp_face` and `sharp_edge` become the normals.
- **Materials** are glTF's model of each document ([materials.md](../materials.md#saving-with-geometry)). glTF PBR's are written as they were read. OpenPBR's and Standard Surface's are made glTF PBR by MaterialX's translation graphs. Their pictures are inside the file, each picture, sampler and texture once.

**USD** is written by `usd-core` (`geometry/usd_write.py`), Z up in metres, with its default prim `/root`, as Blender's exporter writes it. `.usd` is binary, and `.usdz` is a package of a `.usdc`.

- **Each mesh** is a Mesh, its faces as they are (not made triangles), with no subdivision. Its loose edges are a linear BasisCurves, and its loose points a Points beside it.
- **Each instance** is an Xform with its transform and name, holding what it places. A geometry placed more than once is written once, under the abstract `/prototypes`, and each instance references it, instanceable.
- **Attributes** are primvars, their interpolation their domain's, with the names reading gives back (`st`, `displayColor`, `normals`). A mesh with no normals of its own is given Blender's. An edge's or an instance's attribute has no place in USD and isn't written, nor are `material_index` and `sharp_face`.
- **Materials** are UsdShade's (`geometry/usd_shade.py`):
  - each is a Material in a `_materials` scope, as Blender's exporter puts them, with the faces of each slot bound to it, by a GeomSubset for each slot where a mesh has several;
  - its document is MaterialX's network, as USD carries MaterialX: each node a Shader named as the document names it, its `info:id` the node's definition, each nodegraph a NodeGraph, and its surface the Material's `outputs:mtlx:surface`;
  - beside it, a UsdPreviewSurface of glTF's model of it is its `outputs:surface`, for what reads USD without MaterialX (Blender's importer, Apple's Quick Look) ([materials.md](../materials.md#saving-with-geometry));
  - a prototype's materials are inside it, since an instance can't name what's outside what it references.
- **Pictures** are files in `textures/`, named by their content. They're inside a `.usdz`, and beside the others, written with the file; an older one of the same name is the same picture.

A million quads are written as a `.usdc` in about 2 s.

## Blender's jobs

Blender itself does three jobs for JIG. They're **workflow assets** in *3D/Blender* among the [defaults](../../library/sharing/defaults.md), built over [Run Command](../../editors/terminal.md#nodes). JIG has no Blender code: Blender runs as a program of its own and is never imported, because it's GPL.

| Workflow | Does |
|---|---|
| **Render with Blender** (File, Output, Start, End, Device → Files, Log) | Renders a `.blend`'s frames, Start to End, with the scene's camera, engine and format, to Output (`renders/frame_####`, `#` the frame's number). Files are the images' paths |
| **Export with Blender** (File, Save To → Geometry, Path, Log) | Saves a `.blend`'s scene with Blender's own exporters, as Save To's extension says: `.glb`, `.gltf` (its `.bin` beside it), `.usd`, `.usda`, `.usdc`, `.usdz` or `.obj`. Then loads it, as Load Geometry would |
| **Run Script in Blender** (File, Script, Arguments → Output) | Runs Python inside Blender with `bpy`, in File, or in Blender's start-up scene when File is empty. Arguments come after `--` in `sys.argv`, as Blender's `--python` has them. Nothing is saved unless the script saves it |

- **Blender** and **Timeout** are inputs of each. Blender is the program: `blender`, found on the engine's `PATH` as a terminal would find it, or its path (`/opt/blender/blender`). Timeout is how long it may take: 0 for as long as it takes (a render's default), 600 seconds for the others. The Docker image has no Blender.
- **Device**, for Cycles:
  - **GPU** (the default) renders on the GPU Blender's preferences name. Failing that, on every GPU of the first kind it finds (OptiX, CUDA, HIP, oneAPI, Metal), as Preferences › System would. Failing that, on the CPU.
  - **CPU** renders on the processor.
  - **Scene** renders as the file and the preferences say. Blender in the background reads the preferences of the engine's home folder, which a scratch engine's or a service's may not have, so a render left to the scene could fall back to the CPU without saying.

  The Log says which device it used (`Device: OPTIX on …`). Nothing changed is saved as Blender's preferences.
- **How it runs:** `blender --background --python-exit-code 1 --python-expr <job> -- <values>`. Each job is a short script on a String node. It opens File and says what it wrote (`Rendered:`, `Exported:`), which Match Regex reads. Open a workflow to change one (an exporter's settings, say), or append it from Essentials to keep the change.
- **When it fails,** the node says why in a line: a `.blend` that isn't there, an extension it doesn't export, or the script's own error (`KeyError: …`).
- **Agents ask first.** Run Command has side effects, so each job is a tool that asks before it runs, as Run Command does ([ai/tools/approving.md](../../ai/tools/approving.md)). That matters most for Run Script in Blender, since it runs any code.

An agent reaches a Blender that's already open through Blender's MCP server, as it reaches any program's. Blender in an area of JIG's window is planned for v0.9.
