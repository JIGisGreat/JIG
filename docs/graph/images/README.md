# Images

> Status: **Implemented**: references and their sweep, the image nodes, Preview, Media as references, images in messages ([ai/models/replies-and-embeddings.md](../../ai/models/replies-and-embeddings.md#images-in-messages)), images as resources, picked wherever a picture is, Barcode and Read Barcode, EXR read and saved, the transforms and the colour and compositing nodes. Generating images is in [ai/models/generating-images.md](../../ai/models/generating-images.md), its conditionings and latents references too (`tensor:<id>`); the Image Viewer (v0.5) is [editors/image-viewer.md](../../editors/image-viewer.md).

To the user an Image socket is like any other: linked, previewed, saved, or given a path. Underneath, an image is never its bytes in JSON, which would swamp run events, the cache and a model's context. An image value is a short **reference** to a file in the cache, and the file is kept while something uses it.

The engine reads, scales and converts images with [Pillow](https://python-pillow.org/), so the image nodes work without the image runtime. OpenEXR's files are read and written too, keeping their floating-point values.

## Its pages

- [Image values](image-values.md): the `image:<id>` reference, EXR files, how long an image is kept, Preview, Media as references, and images kept as resources.
- [Image nodes](image-nodes.md): Load Image, Image Info and Save Image, saving a list, and Barcode and Read Barcode.
- [Editing images](editing.md): the transforms, the colour nodes and the compositing nodes, Blender's compositor's.

The departures from Blender are below.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Seeing an image full size | The Image Editor, an area showing the image, with Image › Save As | Clicking a shown picture opens it over the window, and its right-click menu has Save As and Open in Image Viewer | A look at full size shouldn't change the layout; the Image Viewer ([editors/image-viewer.md](../../editors/image-viewer.md)) is an area for one kept in view |
| Images kept | Data-blocks in the .blend file, with users, never assets | Resources in the Resource Manager, never assets; workflows naming one are its users, and what picks one elsewhere keeps its own copy | Found where everything made is; a picture picked for an agent or a dashboard outlives the resource |
| Barcodes | None | Barcode and Read Barcode, Format a menu that can be linked, as Save Image's is | A code is a picture a workflow makes or reads like any other; Format hides the inputs it doesn't use without changing the node's sockets, so it needn't be a property |
| Scale | Relative, Absolute, Scene Size and Render Size; X and Y each a size | Relative and Absolute; Absolute's 0 keeps the shape from the other | JIG has no scene or render size; a width alone is what's most often wanted |
| Rotate's canvas | Kept, the corners cut off | Kept, or grown to hold the whole image with Expand | Straightening a photo wants it kept, turning a picture to fit wants it whole |
| White Balance | Color Balance's White Point method, with Input and Output Temperature and Tint | A node of its own, with the Input's Temperature and Tint and a Factor; the Output is Blender's neutral, 6500 K and Tint 10 | Correcting a photo's light is the common job, found by its name; Blender's numbers carry over |
| RGB Curves' Black and White Level | Colours of any value, in linear light | Colours as JIG's colour socket holds them, sRGB's 0 to 255, made linear | JIG's colours are hex; a level past white is White Level at white and the curve above 1 |
| A picture's colour | Premultiplied as it's read, and changed so | Changed straight by the colour nodes, Mix Image and Set Alpha, an EXR's premultiplied as Blender has it; composited premultiplied by Alpha Over | A picture's half-clear edge then changes as the rest of it does, as photo editors do |
| An image as a Factor or Alpha | A socket that takes a number or an image | A number, and a Mask image beside it that scales it | JIG's sockets hold one type; the Mask keeps the number for its usual job |
| Combine Colour's channels | Each a number when not linked | Images; one not linked is 0, and Alpha 1 | An image socket has no widget; a flat channel is rarely wanted |
| Images of different sizes | Centred, sampled at a half pixel when their sizes differ by an odd number | Centred to the whole pixel, the odd one left at the right and the top | A pixel moved stays sharp, and the bottom-left, where Blender counts from, stays on a pixel |
| Mix's name | Mix | Mix Image | One Add menu searches every pack's nodes, and Media has Mix Audio |
