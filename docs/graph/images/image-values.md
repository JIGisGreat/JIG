# Image values

> Status: **Implemented**. `engine/jig/images.py`, `exr.py`, `references.py`, `image_resources.py`.

This page covers what an image value is: a reference to a file in the cache, how EXR files are read, shown and saved, how long an image is kept, how a Preview shows one, Media given to models by reference too, and images kept as resources in the Resource Manager. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## References

- **The value is a reference**, the string `image:<id>`. The id is the first 16 characters of the file's SHA-256, so the same picture is stored once and a reference never names two.
  - The file is in the cache folder's `images/`, as written: PNG for what a model generates. A TIFF Load Image reads stays one, but a chat keeps one as PNG ([editors/chat/composer.md](../../editors/chat/composer.md#pictures)).
  - It's served by `GET /api/images/<id>` with its type. A TIFF or an EXR, which Chrome and Firefox don't show, is served as a PNG of it, made each time it's asked for. The browser caches it for good, since it can't change.
  - A Preview loads it as any picture.
- **A path is an image too**, as a path is Media ([nodes/media/README.md](../../nodes/media/README.md)). A String or a path output links into an Image input, relative to the files folder, and a model gives a file's name or a reference it was given. A reference is short and can't be retyped wrongly. So a tool's result gives models the reference, with the picture only for a model that can see ([ai/models/replies-and-embeddings.md](../../ai/models/replies-and-embeddings.md#images-in-messages)).
- **Where a reference is found:** the cache's `images/` first, then the [image resources](#images-as-resources), then the folder of the chat the run is for. So a reference a chat kept still works after the cache has let it go. An id found nowhere is an error saying the image is gone, and to run the node that made it again.
- **Reading one** checks it's a picture Pillow knows (PNG, JPEG, WebP, GIF's first frame, BMP, TIFF) or an [EXR](#exr), within Pillow's limit on its pixels. So a file that would unpack to gigabytes is refused rather than read.

## EXR

OpenEXR's files, which Pillow can't read, are read through the Academy Software Foundation's own bindings (`OpenEXR`, with NumPy), keeping their floating-point values.

- **Layers.** A file is single-part or multi-part. A part's channels are grouped by their names' prefixes (`diffuse.R`, `diffuse.G`). A layer is named by its part's name and its prefix, joined with a dot (`beauty`, `beauty.normal`, `diffuse`). The channels with no prefix in an unnamed part are the file's own, unnamed layer. A channel sampled at less than every pixel is left out.
- **One layer is kept.** Load Image's Layer picks one; empty is the unnamed layer, else the first. The reference is a `.exr` of that layer alone, its channels named without the prefix and its values as stored (half or float). So a reference is always one image. A file of only its unnamed layer is kept as it is.
- **Shown** as Blender's Standard view transform shows it: R, G and B made sRGB from linear and clipped, A straightened (an EXR's is premultiplied), eight bits a channel. Y alone is grey. Any other channels (a normal's X, Y and Z, a depth's Z) are shown as their first three, or one as grey.
  - So a Preview, a thumbnail, Save Image's PNG, JPEG or WebP and a model are given that picture (a float TIFF's grey too).
  - The Image Viewer draws and samples the values themselves (`GET /api/images/<id>/pixels`, half floats), through its own view transform (editors/image-viewer.md#colour-management).
- **Saved** by Save Image as EXR ([Image nodes](image-nodes.md#nodes)), as a single-part file of one layer.
  - An EXR's channels are saved as they are, at Depth, half or float (whole-number channels as they are).
  - A picture's colour is made linear from sRGB and premultiplied by its alpha, as an EXR's is stored, so it reads back as it looked.
  - Compression is Blender's choice of ZIP (the default), PIZ, DWAA or none.

**Timings.** Saving a 4K EXR of four half channels of noise, the worst case, takes 0.2 s with no compression, 0.7 s with PIZ, 0.9 s with ZIP, 1.2 s with DWAA and 1.9 s in floats. A 24-megapixel photo takes about 1 s, and a 4K EXR saved as a PNG 2 s.

A 4K file of four layers (RGBA in halves, a float diffuse, a normal and a depth, 42 MB) takes 0.35 s for Image Info, 0.6 s to read its unnamed layer into the cache, and 1 s for another layer, which is written anew. The kept layer is shown as a PNG in 0.5 s, and its values served in 0.25 s. Noise, the worst case, takes about twice as long.

## Kept while used

Images in the cache are temporary. One is kept while any of these names it, and each time it's shown:

- a result cache entry;
- a run in the queue's list of recent runs (its inputs, events or results, so a Preview of it too);
- an area's state (the layout's, or a dashboard's area widget's: a chat's draft keeps its pictures so);
- a dashboard's workflow form's kept results, with Keep Results on ([editors/dashboard/placements.md](../../editors/dashboard/placements.md#results));
- a State zone's kept state ([../zones/kinds.md](../zones/kinds.md#the-state-kept)).

It's swept an hour after nothing does. What a Repeat or For Each zone's pass makes that nothing names is deleted as the zone moves on ([../zones/how-zones-run.md](../zones/how-zones-run.md#what-a-pass-makes)). If the kept states can't be read, the sweep waits for the next time, rather than delete one only a state names. The sweep asks what's used just before it deletes, all together, so a run that names an old image while the folder is being read keeps it.

**When it sweeps:** when the engine starts, when nothing but a kept state uses any image (the result cache doesn't outlive the engine), and every ten minutes after.

**Other files swept the same way:**

- the image nodes' conditionings and latents (`tensor:<id>`, in the cache's `tensors/`, [ai/models/generating-images.md](../../ai/models/generating-images.md));
- the audio MCP tools give (the cache's `mcp-audio/`, named by its file's path, [ai/mcp/call-mcp-tool.md](../../ai/mcp/call-mcp-tool.md));
- Speak Text's speech (`spoken/`, [ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#speaking));
- geometry (`geometry:<id>`, in `geometry/`, [nodes/geometry/the-value.md](../../nodes/geometry/the-value.md));
- materials (`material:<id>`, in `material/`, the images one names kept while it is, [nodes/materials.md](../../nodes/materials.md#the-material-value)).

**What should last is saved:** Save Image to the files folder, a resource, or a chat keeping a copy of each image its messages reference in its own folder (`chats/<id>/images/`), as agent pictures are kept in the agent's ([ai/agents/agents.md](../../ai/agents/agents.md)). A chat's run looks there after the cache. A picture found only there is put back in the cache when it's shown or given to a tool, so the nodes the tool runs find it. That's the rule for every result: nothing is kept without a node that keeps it ([../../PHILOSOPHY.md](../../PHILOSOPHY.md#graph-principles)).

## Preview

A Preview of an `image` shows the picture on the node at the node's width, its shape kept. The results panel, Info and chats show it the same way, wherever a value is shown (`ImageView.svelte`). A list of images is a grid of squares, the first 16 and how many more. Folded, the line says "Image" or "16 images". An image swept from the cache says it's gone, and to run the node that made it again.

- **Clicking one** shows it full size over the window, smaller if it doesn't fit. Escape or a click closes it. While it's shown it has the keys, so no shortcut acts unseen behind it, Ctrl+Z included.
- **Right-clicking one** offers View Full Size, **Open in Image Viewer** ([editors/image-viewer.md](../../editors/image-viewer.md)), Copy Reference, **Save As…** and **Keep as Resource** ([below](#images-as-resources)), which is left out for one kept already.
  - Save As is the file dialog, with Save Image's Format (PNG, JPEG, WebP, EXR), Quality (JPEG's and WebP's), Depth and Compression (EXR's) in its sidebar, kept for the next save.
  - Changing Format changes the name's extension, as Blender's does.
  - The image is saved by Save Image's operation (`POST /api/images/{id}/save`), replacing a file of that name, as the dialog's red name warns.

A 24-megapixel photo is on the node 0.6 s after Ctrl+Enter, Load Image's copy into the cache included. One picture shown is the whole file, scaled by the browser. A grid's are thumbnails, 256 pixels on their longer side (`GET /api/images/<id>?size=`, [editors/image-viewer.md](../../editors/image-viewer.md#thumbnails)). An Image Viewer set to Follow Previews shows the image a Preview showed last, as Blender's Image Editor follows the Viewer node ([editors/image-viewer.md](../../editors/image-viewer.md#following-a-preview)).

## Media as references

Media gets a reference too, at the edge where a model sees it. A Media output in a tool's result is given to the model as `media:<id>` (`{"Media": "media:3f2a…"}`). It's the recipe's canonical JSON, keys in order, kept in the cache's `media/` as `<id>.json`, the id its SHA-256's start as an image's is.

A tool's Media argument takes one back, alone, in a list or inside a recipe. So a model passes a recipe on whole rather than dropping its steps or retyping them wrong, in fewer tokens. One that's gone is an error saying to run the tool that made it again. Between nodes the value is still the recipe ([nodes/media/README.md](../../nodes/media/README.md)): it's small, and the editing nodes add to it.

- **Kept while used**, as images are ([above](#kept-while-used)): what the result cache, the kept runs, forms' kept results and kept states name, swept in the same pass. References are shared code (`references.py`): the ids, the folder and the sweep.
- **Kept by a chat.** When a turn's reply is saved, each recipe its messages name is copied into the chat's folder (`chats/<id>/media/`). A run of that chat looks there after the cache, so a reference in its history works the next day. Deleting the chat deletes them.

## Images as resources

An image can be kept as a resource: browsed, renamed, described and filed in catalogues in the Resource Manager, as everything is ([editors/resource-manager.md](../../editors/resource-manager.md)). It's `data/images/<id>.webp`, with its name, description, catalogue, width and height in `<id>.json` beside it. Its key is the same `image:<id>` reference, so an Image socket takes one as it is (`image_resources.py`).

- **Imported cleaned up:** turned the way its EXIF says, its metadata (camera, place) dropped, converted to sRGB from its colour profile, and scaled so its longer side is at most 2,048 pixels (a smaller one isn't enlarged). It's saved as WebP at quality 90, its transparency kept; an animation keeps its first frame. A picture that's already that is kept as it is. Its id is the kept file's, so importing the same picture again finds the one there, renamed when a name is given.
- **Imported from:**
  - the Resource Manager's New › Import Image… (a file, in the file dialog);
  - a picture dropped on the Resource Manager from this computer;
  - a Preview's Keep as Resource;
  - a picture dropped or pasted onto a canvas ([editors/window/canvas-items.md](../../editors/window/canvas-items.md#pictures-on-a-canvas));
  - **Import Image** (`library.import_image`: Image, Name and Catalogue → Image).

  All use the same operation (`POST /api/resources/images`, `…/upload` for a dropped one's bytes).
- **Not an asset.** It isn't offered in Add menus, so it's never marked as one.
- **In packages** it goes with whatever names it, and in every backup, with its record, kept under its id at the other end ([library/sharing/packages.md](../../library/sharing/packages.md#image-resources)).
- **Its users are workflows and layouts that name it.** An Image socket or constant holds its reference as it is, and so does a layout's Image, Poster or background picture ([editors/layout-editor/components/pictures.md](../../editors/layout-editor/components/pictures.md#pictures)). So a saved workflow or layout naming it is its user, listed and counted as any resource's are ([editors/resource-manager.md](../../editors/resource-manager.md#users)). What picks one elsewhere (an agent's picture, below) copies it, so isn't a user.
- **Deleting** asks first, saying how many use it. Its picture moves into the cache's `images/`, kept there as any image is ([above](#kept-while-used)). So its reference works a while longer, and undo imports it again with its key. After that, a workflow naming it finds it missing. Update Image and Delete Image are the nodes for the rest; Move to Catalogue files it.
- **Its actions** in the Resource Manager (its right-click, Resource menu and sidebar) are a Preview's: View Full Size, Open in Image Viewer, Copy Reference and Save As….
- **Tiles** show a 256-pixel copy, made the first time one's asked for (`data/images/thumbnails/`, `GET /api/resources/images/<id>/thumbnail`), so hundreds of them load quickly.

**Picked wherever a picture is:** an agent's avatar or chats' background, a chat's picture, a dashboard's background, an area's or Preferences' background, and a picture attached in the chat composer.

- **The file dialog** for a picture offers Files and Resources (`choosePicture`), the one last used opening next. Resources shows the images as the Resource Manager's tiles, searched by name, description and catalogue, the arrow keys moving across them as there (`ImagePicker.svelte`).
- **What's picked** gives its reference where a file gives its path, and the operations take either (`image_file`). So it's copied into the place's folder as a file is, and deleting the resource leaves it.
- **Nodes.** Load Image takes one too, as it is. Set Agent Picture, Set Chat Picture and Set Dashboard Picture copy it the same way: each one's Path is a picture's ([../nodes/input-widgets.md](../nodes/input-widgets.md#paths)), so its dialog offers Resources, and it can be typed or linked as text. An image dragged from the Resource Manager onto a node editor adds a Load Image with it.
- **Kept by reference.** A layout's Image, a Video's Poster and every background's Picture pick one this way too, but keep it by its reference rather than copying it. So a Page published with one carries the picture as the resource is then.
