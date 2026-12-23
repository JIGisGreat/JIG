# Image Viewer

> Status: **Implemented.** Blender's Image Editor, for viewing: picture files, image resources, runs' image results, and the image a Preview showed last. It shows EXR files a layer at a time, and saves EXR. It draws on the GPU through Blender's view transform, and shows the results of the transform, colour and compositing nodes ([graph/images/editing.md](../graph/images/editing.md#transforms)). It has annotation layers ([annotations.md](annotations.md#on-an-image)), and marks a picture for Segment.

Editor type `image` (`src/lib/editors/image/`). As every editor does, an area keeps what it shows and where it's looked at.

## Layout

- **Header:** the Image and View menus. In the middle, the image shown, in a data-block selector (its browser, Open, Close). On the right:
  - an EXR file's Layer ([below](#exr));
  - the zoom as Blender says it (1:1, 4:1, 1:8, or a percentage between);
  - Colour Management ([below](#colour-management));
  - Display Channels;
  - Follow Previews;
  - the toolbar's and sidebar's buttons.
- **Toolbar (T):** Sample, then the Annotate tools, in a column down its edge, as Blender's Image Editor has them in View mode ([annotations.md](annotations.md#on-an-image)). While a picture is being marked, Point and Box come before them ([below](#marking-for-segment)).
- **Body:** the image, drawn with WebGL2, on a checkerboard where it's transparent ([below](#looking-at-an-image)), with its annotation layers over it. With nothing shown, the body has Open and a word on dropping a picture.
- **Sidebar (N):** its Image and View tabs, then Docs and Editor Settings ([below](#the-sidebar)).

## What it shows

- **A file**: a picture the engine reads (PNG, JPEG, WebP, GIF, BMP, TIFF, EXR). It's opened with Image › Open… (Alt+O), whose file dialog offers Resources too; from the File Browser (double-click, Enter, or the sidebar's View); from Find Anything; or dropped from a File Browser. It's read into the engine's images as Load Image reads it ([graph/images/image-values.md](../graph/images/image-values.md#references)), so a TIFF or an EXR is shown. It's read again when the file changes on disk.
- **An image resource**, from Open's Resources, the header's browser, or the Resource Manager's Open in Image Viewer.
- **A run's image result**: the header's browser lists the images in the latest runs' results in the log (Info's), each by its output and workflow. A Preview's picture has Open in Image Viewer in its right-click menu.
- **The image a Preview showed last**, while the viewer follows Previews ([below](#following-a-preview)).

**The header's browser** ([window/area-header.md](window/area-header.md#browsers)) has those four: Follow Previews, the images opened this session, Run Results and Resources. Each is under its heading, and the last three have a tab each. Recent is Follow Previews and the images opened, the last first.

Its details panel shows the image pointed at. That's a reference's or resource's thumbnail, or a PNG, JPEG, WebP, GIF, BMP or AVIF file as it is. An EXR or TIFF file is shown only by its name, since the browser can't draw it.

What the viewer shows is the area's: the path or reference, its name and where it came from. So the layout keeps the image while it's shown ([graph/images/image-values.md](../graph/images/image-values.md#kept-while-used)).

## Looking at an image

- **Zoom:**
  - the wheel zooms about the pointer, by 1.25 a notch;
  - Numpad + and Numpad - zoom about the centre;
  - Numpad 1, 2, 4 and 8 zoom to 1:1, 1:2, 1:4 and 1:8;
  - View › Fractional Zoom goes from 8:1 to 1:8.

  Past 1:1 the pixels are drawn square, unsmoothed, as Blender draws them.
- **Pan:** middle-drag.
- **Home** (View › Frame All) frames the image at the largest power of two that fits, with no margin kept. It fits it in what the toolbar and sidebar leave of the body while they overlap it: the image is centred there, not behind them. **Shift+Home** (Frame All Fit) fits it exactly. A newly shown image is framed as Home frames it, and keeps that as the area is resized until it's zoomed or panned.
- **Display Channels**, as Blender's, from the header, View, or the image's right-click menu:
  - Colour and Alpha: over the checkerboard;
  - Colour: opaque, with the colour a clear pixel keeps;
  - Alpha: as grey;
  - Red, Green or Blue: each as grey, through the view transform.
- **Sample:** a left-drag shows the pixel under the pointer along the bottom while it's held:
  - X and Y, with Y counted from the bottom as Blender counts;
  - R, G, B and A as stored, before the view transform: from 0 to 255 for a picture, and a floating-point image's values to three places ([below](#exr));
  - its colour as the view shows it, with its hex.

## EXR

An EXR is read as Load Image reads one ([graph/images/image-values.md](../graph/images/image-values.md#exr)): one layer, its unnamed one or else its first, shown as Blender's Standard view transform shows it.

- **Layer:** a file of more than one layer has **Layer** in the header, as Blender's Image Editor has for a multilayer file. It lists the layers by name, the unnamed one as Unnamed. Picking one reads that layer in, keeping the view.
- **Its values:** the canvas draws it from its values, fetched once as half floats (`GET /api/images/<id>/pixels`). So Exposure brings back what's past 1, and Sample gives a value past 1 or below 0 as it is.
- A 32-bit float TIFF is drawn from its values the same way, its grey as it's stored.

## Colour management

The header's **Colour Management** button, named by its View, opens Blender's Color Management panel: **Display** sRGB, **View** Standard, AgX or Raw, **Exposure** in stops, and **Gamma**. The image is drawn on the GPU through them, so dragging Exposure or Gamma redraws as it goes. Each area keeps its own.

- **Standard** shows linear values made sRGB and clipped, as Blender's does: a picture as it was, and an EXR's values past 1 as white.
- **AgX** rolls bright values off toward white and desaturates them, as a camera's film would, so a render's highlights keep their detail.
- **Raw** sends the linear values to the display as they are. A picture looks darker, as in Blender.
- **Exposure** multiplies the linear values by 2 to its power before the view. It goes from -32 to 32, dragged from -10 to 10.
- **Gamma** is applied to the display's values after the view, from 0.01 to 5.

A picture's eight bits are read as sRGB and made linear first, so Standard at Exposure 0 and Gamma 1 shows it as it was. The drawing is `src/lib/colour/`'s, which the [Media Player](video-player.md) and the [3D Viewer](3d-viewer.md) reuse.

## Following a Preview

As Blender's Image Editor follows the Viewer node, an Image Viewer set to **Follow Previews** shows the image a Preview showed last, in any workflow. Turn it on with the header's eye, View, or the browser's first item.

- It changes as each run's Preview shows another image: the first of a list.
- It follows until another image is picked.
- With no Preview of an image yet this session, it says so.

## Marking for Segment

A Marks input's **Draw**, on [Segment](../ai/models/editing-images.md#segmenting), opens the picture its node gets in the pop-up Image Viewer (`marking.svelte.ts`). **Point** and **Box** are at the top of its toolbar, Point chosen, and a line over the picture says what each does:

- **Point:** a click includes what's under it, drawn green. Ctrl+click leaves it out, drawn red with a bar, as Ctrl takes away from a selection in Blender.
- **Box:** a drag draws a box round an object.
- **Right-click** a mark for Delete Mark, or anywhere for Clear Marks. The widget's × clears them too.

Each mark is written to the node as it's made, so Ctrl+Z takes it back, as with any edit to the workflow. D and the Annotate tools still draw annotations, and choosing one puts Point and Box down. The marks are shown only in the pop-up, while it shows that picture. Closing it ends the marking.

## Menus and keys

- **Image:** Open… (Alt+O), Save As… (Shift+Alt+S), Copy Reference, Keep as Resource (left out for one kept already), Show in File Browser (a file's), Close. Save As is a Preview's ([graph/images/image-values.md](../graph/images/image-values.md#preview)): the file dialog with Format (EXR too, with Depth and Compression) and Quality, starting from the image's name.
- **View:** Toolbar (T), Sidebar (N), Follow Previews, Frame All (Home), Frame All Fit (Shift+Home), Zoom In and Out, Fractional Zoom, Display Channels, and the area's menu.
- **Right-click** on the image: Copy Reference, Keep as Resource, Save As…, Delete Annotations (while it has any) and Display Channels.
- **Annotating:** D and a drag draws, Alt+D a line, Shift+Alt+D a polygon, and D with a right-drag erases, as in the Node Editor ([annotations.md](annotations.md#drawing)).

## The sidebar

**Image** shows what Image Info says (`GET /api/images/<id>/info`, Image Info's operation):

- the image's name;
- where it came from: a file and its path, a resource, a run result with its workflow and output, or a Preview with its node;
- its reference;
- its size in pixels, format and file size;
- whether any of it is transparent, and its channels and depth;
- a file's layer and how many it has.

Under them are Show in File Browser, Save As… and Keep as Resource.

**View** is Blender's Annotations panel: the image's annotation layers ([annotations.md](annotations.md#on-an-image)).

## Thumbnails

A grid of pictures (a Preview of a list of images) shows thumbnails rather than whole files. `GET /api/images/<id>?size=` gives a picture's copy at 64, 128, 256 or 512 pixels on its longer side:

- never enlarged;
- turned as its EXIF says;
- as WebP;
- made each time it's asked for, and kept by the browser for good, since an id's picture never changes.

A JPEG is decoded at a fraction of its size for it.

## Performance

These were timed in the browser suite's headless Chromium. It draws WebGL2 on the processor (SwiftShader), so it's slower than a graphics card would be.

- A 24-megapixel JPEG opened from the File Browser is drawn 0.43 s after the double-click, its reading into the engine's images included: decoding 0.15 s, putting it on the GPU 0.12 s, the first draw 0.11 s.
- A PNG of the same size takes 0.85 s.
- A 4K EXR of four layers takes about 1 s: its layer read in, then its half floats fetched ([graph/images/image-values.md](../graph/images/image-values.md#exr)).
- Each notch of the wheel, a pan or a change of Exposure redraws it in 1 ms, and a sample reads one pixel.
- The JPEG's 256-pixel thumbnail takes 0.05 s to make, the PNG's 0.3 s.

## Departures from Blender

| Feature | Blender | JIG | Why |
|---|---|---|---|
| What an Image Editor shows | Images loaded into the blend file, picked from the data-block menu; the Viewer node's and the Render Result among them | Files, resources and runs' results, in one browser, with Follow Previews first | JIG has no list of loaded images: an image is a file, a resource or a run's reference |
| Following the Viewer | Pick Viewer Node in the data-block menu | Follow Previews, which follows the last Preview of an image in any workflow | A workflow can have many Previews, and several workflows run |
| Sample's values | Each channel as a float, then colour-managed and HSV values | R, G, B and A from 0 to 255 for an 8-bit picture, an EXR's as stored, and the hex of what's shown | One line along the bottom; what's shown is the swatch and its hex |
| Where colour management is set | The scene's Color Management panel, in the Properties editor, shared by every editor | A Colour Management pop-over in the Image Viewer's header, kept by each area | JIG has no scene: an area is what's looked at |
| Displays, views and looks | Displays (sRGB, Display P3, Rec.1886, Rec.2020), views (Standard, Khronos PBR Neutral, AgX, Filmic, False Color, Raw), Looks and Curves | Display sRGB; Standard, AgX and Raw; no Looks or Curves | The views a render and a picture need most; the rest can follow |
| AgX | OpenColorIO's AgX, a LUT | Troy Sobotka's AgX by a fitted curve, over a narrower range of stops (Benjamin Wrensch's minimal AgX) | Drawn in a shader with no LUT; close, not the same |
| An EXR's layers and passes | Layer and Pass menus, a multilayer file's view layers and their passes | One Layer menu, each layer by its part and prefix | JIG reads any EXR, not only Blender's multilayer naming, so a layer is what a file's names group |
| Painting, masks, UV editing | Modes of the Image Editor | Not offered; a picture is marked with points and boxes for Segment, whose model makes the mask | JIG views images; edits are nodes ([graph/images/editing.md](../graph/images/editing.md#transforms)) |
