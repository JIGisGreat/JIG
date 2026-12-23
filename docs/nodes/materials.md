# Materials

> Status: **Implemented**: the 3D Viewer on three's `WebGPURenderer`; [MaterialX's definitions as nodes](#the-nodes); [the material value](#the-material-value), with Load Material and Save Material; [materials on geometry](#materials-on-geometry), with Set Material and glTF's and OBJ's materials read as glTF PBR; the 3D Viewer's Material Preview drawing them; [saving them with geometry](#saving-with-geometry) as glTF's and USD's, and reading USD's; [panels](#panels); Set Material's Selection as a field; and MaterialX's nodes [merged with JIG's nodes](#merged-with-jigs-nodes): MaterialX's sockets JIG's own, its math, conditional, channel and compositing nodes JIG's, and fields written into a material.

Blender's materials are node trees of its own shader nodes. JIG's are made of MaterialX's nodes instead. MaterialX is the open standard that USD and most renderers read. A material is a value in an ordinary workflow, built by the nodes under the Add menu's 3D › Material and shader headings (`nodes/material/`). Those nodes are made from MaterialX's own definitions (`engine/jig/materials/`).

## The libraries

MaterialX 1.39.5's `libraries/` (Apache-2.0) are kept in the engine as data, in `engine/jig/materials/libraries/`. They hold its standard library, its PBR library, its surfaces (OpenPBR, Standard Surface, glTF PBR, UsdPreviewSurface and the rest), their node graphs, and its translation graphs, without its shader code. JIG doesn't use the `MaterialX` package, which has no wheel for Linux on arm64.

- **Read once**, the first time they're asked for, with `lxml` (`definitions.py`). JIG takes each `<nodedef>` of a default version, leaves out older ones, and fills in what one inherits. This takes about 50 ms.
- **Descriptions** of each standard node and its ports come from MaterialX's specification, since the definitions don't carry them. They're kept beside the definitions in `descriptions.json`, respelled in Canadian English, with the ports' names in them too.
- **A newer MaterialX** is brought in by `scripts/materialx-libraries.py`. It downloads the release's source, copies the definitions and writes the descriptions. A test checks they're the version the engine names.

## The nodes

Each of MaterialX's nodes is a node type, `material.<node>` (`material.open_pbr_surface`, `material.mix`). They're made from the definitions as the engine starts (`making.py`), so the editor draws them as it draws any node.

- **Which:** the standard library's nodes, except Dot (JIG has reroutes), Volume Material (there's no volume shader) and Ramp's own helper; and OpenPBR Surface, Standard Surface and glTF PBR, with glTF's image nodes. A definition with a matrix is left out, since there's no matrix socket. So is a node with only those (Transpose, Determinant, Create Matrix, Invert Matrix).
- **Type:** a node's definitions for each set of types are one node with a Type property, as Blender's Mix has its Data Type. The Types are Float, Colour, Colour and Alpha, Vector 2D, 3D or 4D, and Shader. Where two give the same type, the inputs that tell them apart are in brackets: Mix's Colour (Float) mixes by a number, and Colour (Colour) by a colour. A node starts on a colour for images, patterns, adjustments and compositing, and on the first Type otherwise.
- **Sockets:** a port of one type in every definition is one socket, named by its id (`base_metalness`). A port of several types is a socket for each, `fg_float`, `fg_vector3`, each shown only for the Types that have it, as Blender's Mix has a socket for each type.
- **Names** are Blender's kind, in Canadian English. The surfaces' inputs keep MaterialX's own (`uiname`), respelled (Base Colour). The rest are named in `names.py`: If Greater or Equal for `ifgreatereq`, U Address Mode for `uaddressmode`. The Add menu's search finds a node by MaterialX's name too.
- **Headers** have the colours of Blender's shader nodes: green for the surfaces (Shader), orange for images and patterns (Texture), and blue for the rest (Material).

### Inputs

- **A value input** is one of JIG's own sockets: Float, Integer, Boolean, Colour (of three or four), or Vector 2D, 3D or 4D (`values.py`). Blender's shader and geometry sockets are one set, and so are these. It takes a [field](../graph/fields.md#fields-into-materials).
  - **Unlinked**, its widget gives its constant, from MaterialX's default, with bounds from its `uimin` and `uimax`. A factor's is a slider from 0 to 1.
  - **Linked**, it takes another node's shader value, a field, or a value as its constant. It converts as JIG's links convert, through MaterialX's Convert (`fields/value.retyped`): a Float into a Colour is a grey, and a Colour of four into one of three loses its alpha. A value into a Shader goes through Convert too, as Blender converts a colour into a shader.
- **A uniform input**, which MaterialX doesn't let a node feed (an image's Frame Offset, its File), takes one value, not a field. One with options is a menu: Space's Model, Object or World, or glTF PBR's Alpha Mode.
- **An image's File** is an Image socket: a Load Image's output, or a path.
- **One read from the geometry** (a texture coordinate, a normal or a tangent) has no widget, as Blender hides it. Unlinked, the geometry's own is used.
- **A shader input** takes a Shader: Surface Material's Surface Shader and Back Surface Shader, and Mix Shader's. Inputs of shaders no node gives (displacement, volume, a BSDF) are left off.

### Panels

A node's inputs are in [panels](../graph/nodes/menus-and-panels.md#panels) by MaterialX's `uifolder`, as Blender folds Principled BSDF's (`materials/panels.py`). For example, OpenPBR Surface has Specular, Transmission, Subsurface, Fuzz, Coat, Thin Film, Emission and Geometry. Standard Surface's and glTF PBR's are alike, and Unified Noise has Post Process and Fractal.

- **The first folder** (Base, Common, a glTF image's Image) isn't a panel. Its inputs are drawn outside the panels, as Principled BSDF's Base Colour and Roughness are, with any input that has no folder.
- **Names:** a folder's name is respelled, and so is its id (`colour`).
- **No panels:** a node of one folder, or none, has no panels.

**A panel's toggle** is its first input, drawn in its header, when that input is a Float or a Boolean and either is named after the panel (Standard Surface's `coat`, glTF PBR's `clearcoat`) or is its weight (OpenPBR's `coat_weight`). It says how much of the layer there is. A panel whose first input isn't, such as OpenPBR's Emission (its Luminance) or Geometry, has no toggle.

### What a node gives

A node's output is a **shader value**: a node graph of the nodes that made it (`value_graph.py`, docs/graph/fields.md#the-value).

- **Each node** has an id made from what it is: the definition it was, by name, and what each input was given, a constant or a link to another node's output.
- **The value** names its node and the output read: `{"nodes": {"1f…": {"nodedef": "ND_open_pbr_surface_surfaceshader", "inputs": {"specular_roughness": 0.25}}}, "nodename": "1f…", "output": "out"}`.
- **Only what changed.** An input left as its definition has it isn't written, so a value holds only what was changed.
- **Colours** are made linear from the sRGB a widget shows, since MaterialX's are linear. A Colour of three is opaque in a Colour and Alpha.

A shader value is a [field](../graph/fields.md#the-value), and each value output has a field's diamond. It links into JIG's math and colour nodes, which give one in turn. It also links into a geometry node's field input, which works it out on the geometry, MaterialX's patterns and images too ([fields.md](../graph/fields.md#textures-on-geometry)). A Shader links only into another shader input, as Blender's does. Surface Material's output is a [Material](#the-material-value).

## Merged with JIG's nodes

MaterialX's math, conditional, channel and compositing nodes are JIG's own. Math, Vector Math, Integer Math, Clamp, Map Range, Mix, Compare and Switch, Boolean Math, Combine and Separate XYZ, and Combine and Separate Colour give MaterialX's nodes when a field or a shader value comes in. So a material is built with the nodes the rest of JIG uses, as Blender's shader editor shares its Math and Mix ([math.md](math.md#mix-and-colours)).

Each MaterialX node they replace is kept, so a workflow made with it still runs. But it's out of the Add menu, search and agents' list, as Blender keeps its old Mix RGB (`materials/merged.py`, `legacy` on the node).

- **The format's step** (version 14, [graph/model.md](../graph/model.md#versions-and-migration)) makes each one JIG's node where that does the same for its Type:
  - Add of floats becomes Math's Add; of vectors, Vector Math's; of colours, Mix's Add by 1;
  - Modulo becomes Math's Floored Modulo;
  - Remap and Smooth Step become Map Range;
  - Mix, Plus, Minus, Difference and Screen become Mix's blend modes, with the background as A;
  - If Greater, If Greater or Equal and If Equal become a Compare deciding a Switch, or, of a Boolean Type, a Compare of the same operation;
  - And, Or, Xor and Not become Boolean Math;
  - Combine and Separate become Combine and Separate XYZ or Colour;
  - a Convert that's linked becomes its link;
  - Mix of shaders becomes Mix Shader.

  A Type no node of JIG's does the same for (Add of a Colour and Alpha, Mix by a colour, Clamp of vectors) stays as it was.
- **Its values:** a port left unset is given MaterialX's default. A number moved onto a vector or colour socket becomes its every component, or its grey. Moved onto a socket of one number, such as Combine XYZ's Y, Mix's Factor or Refract's IOR, it's the number itself.
- **Kept as it was:** what each Type becomes, with its ports' socket ids and defaults, is written out as data as version 13 had them (`migrate_materials.json`). So a later change to MaterialX's definitions or JIG's nodes doesn't change what an old workflow becomes.
- **MaterialX's own** stay under 3D's shader headings: its surfaces, textures, patterns and geometric inputs, and the math, adjustment and compositing nodes JIG has none of (Transform Point, Normal Map, Place 2D, Range, Luminance, HSV Adjust, Colour Correct, Overlay, Burn, Dodge, Over and the rest).

## The material value

A Material is a MaterialX document. It's kept in the cache as `material:<id>`, named by its content as geometry is (`materials/store.py`), and swept once nothing names it ([graph/images/image-values.md](../graph/images/image-values.md#kept-while-used)).

Between nodes it's `{"material": "material:<id>", "surface": "material.open_pbr_surface", "nodes": 3, "images": ["image:<id>"]}`: its surface shader's node type, how many nodes make it, and the images it names, which are kept while it is. A `.mtlx` file's path is a Material too, read as Load Material reads it.

- **Written** by Surface Material from its shader value (`document.py`), as MaterialX 1.39's XML in `lin_rec709`.
  - Each node is an element named by its kind and place (`open_pbr_surface1`), with its definition named. Nodes come upstream first, and the material last.
  - A constant is an input's `value`. A link is its `nodename`, with `output` when the node has several.
  - A value is walked with a stack, and each node of its graph is written once.
- **Checked** against the definitions. A definition, an input, or a link of the wrong type that MaterialX doesn't have is refused, naming it. So a value an agent wrote by hand fails at Surface Material, not in a renderer.
- **Images:** an image's File given as a path is read into the cache as an image (`image:<id>`) as the material is made, so the material doesn't change when the file does. An image of colour is read as `srgb_texture`, as Blender's Image Texture reads one in sRGB. An image of a Float or Vector is read as it is.

## Load Material and Save Material

- **Load Material** reads a `.mtlx` file into the cache, nodegraphs and all. It's checked as above: each node must be a kind the libraries (or the file's own definitions) define, each input one they give it, and a material must be in it. Each image it names, with its `fileprefix`, is read from beside it into the cache. Refused are: an image elsewhere, one by tile or frame (`<UDIM>`), and a file that includes another.
- **Save Material** writes a material as a `.mtlx` file, as the save nodes save (Folder, File, If Exists). Each image goes beside it, named by the file and its node (`wall_image1.png`), and the file names it. Read back, it's the same material.

## Materials on geometry

A mesh's materials are Materials, kept on it by slot as their documents. So a geometry holds everything it's drawn and saved with ([geometry/the-value.md](geometry/the-value.md#materials)).

- **Set Material** (Geometry, Selection, Material → Geometry), in 3D › Material, is Blender's.
  - It gives every face of the mesh, and of every mesh its instances place, the material as its only slot (`material_index` gone). With no material, the faces have none.
  - With a Selection [field](../graph/fields.md) picking some faces, the material is found among the mesh's slots, or added after them, with an empty slot first where the mesh has none. Those faces name it, and the others keep theirs, as in Blender.
  - The document and its images are copied into the geometry.
- **glTF's and OBJ's materials** are read as documents of MaterialX's glTF PBR node, as MaterialX's own glTF loader makes them (`materials/from_gltf.py`).
  - The factors are its inputs' constants, `KHR_materials_*`'s too (emissive strength, transmission, specular, IOR, clearcoat, sheen, iridescence, volume, anisotropy, dispersion).
  - Each texture is a glTF image node, with its sampler, texture coordinates and `KHR_texture_transform`.
  - A texture's other channels (roughness in green, metalness in blue) are Extract nodes, and a factor scaling one is a Multiply. Occlusion's strength is a Mix, and a normal map's scale a Normal Map.
  - `KHR_materials_unlit` is Surface Unlit.
  - A name MaterialX can't take (`Car paint.001`) is made one it can (`Car_paint_001`), with the name kept as its `uiname`.
- **Written back** as glTF's (`materials/to_gltf.py`), the same material, for the 3D Viewer and Save Geometry. Another surface is made glTF's as [below](#saving-with-geometry). What MaterialX has no place for is lost: a sampler's minification filter, an extension JIG doesn't know, and a material's side, since every material is double-sided.
- **USD's** are read as UsdShade carries them: a MaterialX network as its document, and a UsdPreviewSurface as glTF's model of it, and so glTF PBR ([geometry/files.md](geometry/files.md#usd)).

## Saving with geometry

Save Geometry writes each material in the file's own terms ([geometry/files.md](geometry/files.md#save-geometry)):

- **glTF:** glTF PBR's document is glTF's material, as it was read. OpenPBR's and Standard Surface's are made glTF PBR as MaterialX's own translation graphs make them (`libraries/bxdf/translation/`, OpenPBR through Standard Surface). They're worked out on the surface's constants (`materials/translation.py`, `gltf_translated.py`):
  - the base colour is darkened by the coat;
  - the roughness is the coat's where it covers;
  - transmission's depth and colour are glTF's volume;
  - the fuzz is its sheen, and the thin film its iridescence.

  Each of glTF's extensions is written only where it does something. OpenPBR's dispersion is worked out from its scale and Abbe number, which the graph mistakes for Standard Surface's Abbe number.
- **Images:** an input linked to an image (Image, Tiled Image, glTF's) is a texture where what the graph makes of it is the image scaled, with its factor as the scale. That's so for the base colour, emission, transmission, the coat, and the specular and sheen colours.
  - Where the scale changes with the image itself (the coat's darkening of the base colour), it's the scale at the input's default.
  - Metalness and roughness share one texture in glTF, its blue and green. So theirs is kept only where it's one image, or the other is nothing.
  - The normal maps, which the graphs pass over, are read from the surface's normal and coat normal.
  - An input linked to anything else (a noise, a mix), and an output mixed with a constant, is worked out at the input's default.
- **USD:** the document itself, as MaterialX's network in UsdShade. Beside it is a UsdPreviewSurface of glTF's model of it, for what reads USD without MaterialX (`geometry/usd_preview.py`). That has the diffuse colour, opacity, metallic, roughness, emissive colour, occlusion, normal, clearcoat and IOR, each texture a UsdUVTexture reading `st`. glTF's other extensions and a texture's transform are in the network alone.

## Preview

A Preview of a material names its surface, its nodes and its images. Right-clicking it opens it in a 3D Viewer, which shows it on Blender's preview sphere and follows a Preview's material as it follows geometry ([editors/3d-viewer.md](../editors/3d-viewer.md#what-it-shows)).

The sphere is given glTF's model of the material (`preview.py`), as [Save Geometry writes it](#saving-with-geometry), which Solid draws. Material Preview draws the document itself ([editors/3d-viewer.md](../editors/3d-viewer.md#shading)).

## In the menus

Materials are in the Add menu's 3D domain, after its geometry. They're grouped as Blender's Shader Editor groups its nodes, rather than by MaterialX's node groups (`materials/menus.py`, a table of its own):

- **Material**: Load Material, Save Material, Set Material.
- **Shader**: OpenPBR Surface, Standard Surface, Surface Unlit, Mix Shader, Surface Material, then glTF PBR.
- **Shader Input**: Constant, the random values, the geometric nodes, Frame and Time.
- **Texture**: Image, Noise, Pattern and Ramp, with glTF's images after Image's own.
- **Shader Colour**: the adjustments.
- **Shader Vector**: bump and normal maps, Place 2D, the rotations and transforms.
- **Compositing**.
- **Shader Utilities**: Safe Power, Triangle Wave, Extract, Switch, Blur.

A node made from a definition the table doesn't place is listed in the menu's Other domain, and a test finds it.

## Departures from Blender

| Blender | JIG | Why |
|---|---|---|
| Its own shader nodes (Principled BSDF, Image Texture…) | MaterialX's, as MaterialX defines them | MaterialX is what USD and other renderers read, so a material goes from JIG to them unchanged |
| Mix Shader's inputs: Fac, Shader, Shader | MaterialX's Mix's: Foreground, Background and Mix, the Foreground at 1 | It's MaterialX's node, written as it is |
| A Colour's value can go above 1 | A Colour widget is sRGB, from 0 to 1; a Vector linked in gives any value | JIG's Colour widget is a picker of sRGB colours |
| Matrices | Left out | JIG has no matrix socket |
| A material exported to glTF: Principled BSDF's inputs as glTF's, an Image Texture linked straight into one its texture, the rest lost | OpenPBR's and Standard Surface's as MaterialX's translation graphs make them glTF PBR, an image the graph scales a texture | The graphs are MaterialX's own account of what each input is in glTF's terms |
| A material's side, Backface Culling | Every material double-sided, glTF's `doubleSided` false read as true | A MaterialX material has no side; Blender's are double-sided until Backface Culling is on |
| A material drawn by its own renderer, EEVEE's or Cycles' | Material Preview draws its document with three's MaterialX loader, on three's physical model, which leaves out subsurface, diffuse roughness, coat darkening and transmission's scattering | MaterialX's own shaders need its C++, which JIG doesn't ship; Material Preview adds what's left out as MaterialX's graph works it out ([3D Viewer](../editors/3d-viewer.md)), short of a renderer's own |
