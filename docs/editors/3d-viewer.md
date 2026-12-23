# 3D Viewer

> Status: **Implemented.** Blender's 3D Viewport, for looking: 3D files, runs' geometry results, and the geometry a Preview showed last ([nodes/geometry/README.md](../nodes/geometry/README.md)), drawn on demand by three.js through the Image Viewer's view transform. Its renderer also draws 3D files' thumbnails in the File Browser ([file-browser/previews.md](file-browser/previews.md#3d-files)). It draws with three's WebGPU renderer, for materials.

Editor type `view3d` (`src/lib/editors/view3d/`). As every editor does, an area keeps what it shows, where it's looked at from and how it's shaded.

three.js and Threlte (`@threlte/core`, `@threlte/extras`, MIT) load only when a 3D Viewer first has something to draw. It draws with three's `WebGPURenderer`, which uses WebGPU where the browser has it and WebGL 2 where it doesn't. That renderer is used because MaterialX's materials are drawn by three's node materials, which only it draws.

## Layout

- **Header:** the View, Select and Geometry menus. In the middle, what's shown, in a data-block selector (its browser, Open, Close), headed Geometry or, while a material is shown, Material. On the right: Overlays; Shading (Wireframe, Solid, Material Preview) with Solid's Colour beside it; Colour Management; Follow Previews; and the sidebar's button.
- **Body:** the geometry over the floor's grid. The view's name is at the top left ("User Perspective", "Front Orthographic"), with the active part's under it, and the navigation gizmo is at the top right. With nothing shown, the body has Open and a word on dropping a file. In a [canvas](window/canvases.md) window it's drawn one to one: the picture is sized to the editor's laid-out size, so an orbit or pan drag is the same at any zoom.
- **Sidebar (N):** its Geometry (or, while a material is shown, Material) and View tabs, then Docs and Editor Settings ([below](#the-sidebar)).

## What it shows

- **A 3D file** that Load Geometry reads (glTF, GLB, OBJ, USD). It's opened with Geometry › Open… (Alt+O), from a File Browser (double-clicked or dropped) or from the command palette. It's read again when it changes on disk.
- **A run's geometry result**: the header's browser lists the geometry in the latest runs' results in the log, each by its output and workflow. A Preview of geometry has Open in 3D Viewer in its right-click menu.
- **A material**, a run's result or a Preview's, opened the same ways. It's shown on Blender's preview sphere, which the engine makes and sends as it sends geometry ([nodes/materials.md](../nodes/materials.md#preview)).
- **The geometry or material a Preview showed last**, while the viewer follows Previews, as the Image Viewer follows a Preview's image ([image-viewer.md](image-viewer.md#following-a-preview)). Turn it on with the header's eye, View › Follow Previews, or the browser's first item.

The engine sends what's shown as binary glTF (`GET /api/geometry`, `geometry_glb`), as Save Geometry writes it, never as lists of numbers in JSON. A reference's glTF is kept by the browser, since it's named by its content. It's turned Z up, as Blender's importer turns it. What it is comes from Geometry Info (`GET /api/geometry/info`). For a file, the two share one read while it's unchanged.

## Looking at it

The view turns around a point, as Blender's 3D Viewport does:

- **Orbit:** middle-drag, a turntable about Z. Dragging over the gizmo does the same.
- **Pan:** Shift+middle-drag; Ctrl+wheel pans across, and Shift+wheel up and down.
- **Zoom:** the wheel, by 1.2 a notch; Ctrl+middle-drag; Numpad + and Numpad -.
- **Without a middle button**, Alt with the left button stands in for it, as Blender's Emulate 3 Button Mouse.
- **Views:**
  - Numpad 1, 3 and 7 look from the front, right and top, and with Ctrl from the back, left and bottom.
  - Numpad 2, 4, 6 and 8 orbit by 15°, and with Ctrl pan.
  - Numpad 9 looks from the other side.
  - Numpad 5 switches between Perspective and Orthographic.
  - The number row does the same, as Blender's Emulate Numpad, since there are no collections to show.
- **Home** (View › Frame All) frames everything, and **Numpad .** (Frame Selected) frames the parts selected, keeping the angle. A newly shown geometry is framed once it's drawn.

Each change of view eases over 200 ms, as Blender's Smooth View. The lens is Blender's viewport's: 50 mm by default, on its 72 mm sensor fitted to the wider side, clipping from 0.01 to 1,000.

**The navigation gizmo** draws the world's axes as the view turns them: X red, Y green and Z blue, with the positive ends named.

- Clicking an end looks along it from there; clicking again looks from the other side.
- Dragging over it orbits.
- Only a press held on it follows the pointer, so hovering does nothing. What the gizmo takes, the view under it doesn't: a press there picks no part.
- The button under it switches Perspective and Orthographic.

## Selecting

A file's parts are the geometry's instances, as Load Geometry reads them. A mesh's many placings come as one instanced node ([nodes/geometry/files.md](../nodes/geometry/files.md#save-geometry)), but are still a part each: they're listed together where the first was, and picked by drawing each instance's number.

- A click selects the part under the pointer. Shift+click adds it or, when it's already the active one, takes it away. A click on nothing selects nothing.
- **A** selects all, **Alt+A** none, and **Ctrl+I** inverts, as the Select menu has them.
- Selected parts are boxed in Blender's orange, the active one (the last chosen) brighter. They're all drawn as one set of lines, however many there are.
- The axes', the selection's, Wireframe's and Single's colours are the design system's (`--view3d-*`).
- The sidebar's Parts list selects the same way.

## Shading

- **Wireframe:** each triangle's edges.
- **Solid:** Blender's studio lighting, which turns with the view, in Solid's **Colour**:
  - Material: each material's base colour;
  - Single: one grey;
  - Random: a colour for each part;
  - Attribute: the points' `Colour`;
  - Texture: the base colour texture.
- **Material Preview:** each material's own MaterialX document ([nodes/materials.md](../nodes/materials.md#materials-on-geometry)), drawn by three's MaterialX loader and lit by a studio room.
  - The engine sends the documents and their pictures with the geometry. The loader is fetched the first time Material Preview is chosen.
  - glTF's model of each material is drawn until then, and in place of a document the loader can't translate, which the browser's console names.
  - Emission is taken in nits, as MaterialX gives it, so a bright one needs Exposure brought down.

**OpenPBR in Material Preview.** Material Preview draws OpenPBR on three's physical model. What that model leaves out is added as MaterialX's graph for it works it out (`openpbr.ts`):

- diffuse roughness, as three's EON diffuse;
- the coat's darkening of what's under it, its colour, the roughness it adds to the specular beneath, and its anisotropy;
- subsurface, as diffuse in its own colour, as MaterialX's real-time shaders draw it lit by a room;
- transmission's scattering: the light its volume scatters back out once, a haze over what's seen through it.

The room is drawn behind the model, blurred as Blender's Material Preview blurs its world, so what's see-through has something to refract. An attribute a material reads (MaterialX's `geompropvalue`) is the mesh's own: a Named Attribute's, or a [field Set Material stored](../graph/fields.md#fields-into-materials). three's loader leaves these out, so the viewer adds them (`materialx-preview.ts`).

**Each document as the viewer draws it.** The loader is given each document as the viewer draws it (`materials/viewer_document.py`), so a pattern lands where a [field](../graph/fields.md#textures-on-geometry) puts it on the geometry:

- What MaterialX reads of the mesh's space (Position, Normal, Tangent, Bitangent, and an input that reads one when left out) is turned back to JIG's Z up, since the glTF drawn is Y up.
- MaterialX's node graphs are given for the nodes it defines by one (Grid, Hexagon, Tiled Circles, Ramp…). three's loader draws them where it has no node of its own, and in place of its own, so Ramp's Radial and Circular are MaterialX's.
- Hex Tiled Image is still three's, laid out with V turned over.

**Faces and overlays.** Faces are drawn with the mesh's normals, or Blender's where it has none of its own: smooth unless they're sharp ([nodes/geometry/attributes-and-shading.md](../nodes/geometry/attributes-and-shading.md#shading)). Loose edges and points are drawn as the file has them, in every shading. **Overlays** are:

- the floor's grid, its cells a power of ten that suits the zoom;
- the floor's X and Y axes;
- **Statistics**, over the view: the parts (selected and all), vertices, edges, faces and triangles, as Blender's.

## Colour Management

The scene is drawn linear, then through the area's Colour Management: View Standard, AgX or Raw, Exposure and Gamma. It uses the Image Viewer's own view transform (`src/lib/colour/view-transform.ts`, [image-viewer.md](image-viewer.md#colour-management)), its maths written again in three's shading language (TSL) from the same constants. The grid and the selection's boxes are drawn with the scene, so they go through it too.

## The sidebar

**Geometry** shows:

- its name and where it came from: a file and its path, a run result with its workflow and output, or a Preview with its node;
- what Geometry Info counts (points, edges, faces, corners, instances), its triangles as drawn, and its dimensions;
- its attributes, each with its domain and type;
- its **Parts**, each by its name, chosen as in the view. A geometry of many instances lists its first 200.

While a material is shown, the tab and its section say Material. With nothing shown, it says so.

**View**, Blender's: Focal Length, Clip Start and Clip End, with Reset.

## Menus and keys

- **View:** Sidebar (N), Follow Previews, Frame All (Home), Frame Selected (Numpad .), Viewpoint (Top, Bottom, Front, Back, Right, Left), Navigation (Orbit Left, Right, Up and Down, Orbit Opposite, Zoom In and Out), Perspective/Orthographic (Numpad 5), and the area's menu.
- **Select:** All (A), None (Alt+A), Invert (Ctrl+I).
- **Geometry:** Open… (Alt+O), Show in File Browser (a file's), Close.
- **Right-click** on the view: Frame All, Frame Selected, Viewpoint and Show in File Browser.

## Nodes

What the viewer shows, a node reads or writes: **Load Geometry** reads a file, **Geometry Info** says what it is, and **Save Geometry** writes one ([nodes/geometry/README.md](../nodes/geometry/README.md)). Looking at it changes nothing.

## Departures from Blender

| Feature | Blender | JIG | Why |
|---|---|---|---|
| What it does | Edits a scene's objects | Shows a geometry; editing is nodes | JIG's geometry is a value made by workflows |
| Selected objects | An orange outline | An orange box | A box is drawn the same for a million triangles as for twelve |
| Wireframe | Each face's edges | Each triangle's edges | glTF is drawn as triangles |
| Auto Perspective | On: a numpad view goes Orthographic, orbiting back | Off: Numpad 5 switches | Switching the camera mid-drag would end the drag |
| The grid in an orthographic side view | Drawn on the view's plane | The floor's, edge on | One grid, the floor's |
| Material Preview's world behind the model | Hidden (World Opacity 0); refraction still sees it | Drawn, blurred | three's refraction sees only what's drawn |
| Overlays and Colour Management | The grid and outlines drawn over the managed image | Drawn with the scene, through the view transform | One pass; the depth they need is the scene's |
| Material Preview's world | An HDRI that lights the model | A studio room that lights it | No picture to ship |
