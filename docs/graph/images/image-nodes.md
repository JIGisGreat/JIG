# Image nodes

> Status: **Implemented**. `engine/jig/nodes/image/`.

This page covers the nodes that load, describe and save images (Load Image, Image Info and Save Image), saving a list of images, and the nodes that make and read barcodes. The nodes that change an image are in [Editing images](editing.md). Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Nodes

The image nodes are in the Add menu's Media domain and the Image category (`nodes/image/`), over the `load_image`, `image_info` and `save_image` operations. `save_image` is also a Preview's Save As ([Preview](image-values.md#preview)). Width and Height are as a picture is shown: a photo turned as its EXIF says, as Media Info gives a video's.

| Node | Does |
|---|---|
| **Load Image** | Path, Layer → Image, Width, Height: a file read and copied into the cache, so the run's results don't change when the file does, or an image resource as it is; a GIF's first frame, and an EXR's one layer ([EXR](image-values.md#exr)), which Layer names. Not cached, since the file can change |
| **Image Info** | Image → Width, Height, Format, Size, Has Transparency, Channels, Depth, Layers: Format as Save Image names it (`png`, `jpg`, `webp`, `gif`, `bmp`, `tiff`, `exr`), Size the file's in bytes, Has Transparency whether any pixel is, not whether it could be; Channels `RGBA`, `RGB`, `Y` (grey), `YA` or an EXR layer's own (`XYZ`), Depth `8`, `16`, `32`, `half` or `float`, and Layers an EXR file's named layers, for Load Image's Layer. No side effects, so an agent uses it without asking |
| **Save Image** | Image, Folder, File, Format, Quality, Depth, Compression, If Exists → Image, Path, Folder, File Name, Paths: saved as the save nodes save ([nodes/media/README.md](../../nodes/media/README.md)), If Exists Overwrite, Number or Error. A list of images is saved [numbered](#saving-a-list). Format (PNG, JPEG, WebP or EXR) gives File its extension, replacing a picture's (`shot.jpg` as PNG is `shot.png`); Quality (90) is JPEG's and WebP's, Depth (Float (Half)) and Compression (ZIP) EXR's ([EXR](image-values.md#exr)). A photo is turned as its EXIF says, its other metadata dropped, a JPEG's transparent parts are white, and a PNG saved as PNG is copied. Image is the one given |

**Timings.** Reading a 24-megapixel JPEG into the cache takes 0.02 s, and Image Info 2 ms. Saving it takes 0.4 s as JPEG, 2 s as PNG and up to 10 s as WebP (noise, its worst case), off the engine's event loop.

**Editing.** The editing nodes change an image into a new reference: the [transforms](editing.md#transforms), the [colour nodes](editing.md#colour) and the [compositing nodes](editing.md#compositing). Media › Annotations reads, writes and draws in an image's annotation layers ([editors/annotations.md](../../editors/annotations.md#on-an-image)).

### Saving a list

Save Image given a list of images, such as VAE Decode's Images or a For Each zone's gathered Image result, saves each one. They're numbered after File by If Exists' own numbering (`files.numbered`), with Delimiter and Padding. The first file is numbered too, so a list of one is numbered as well: `test_generation_001.png`, `test_generation_002.png`…

- **If Exists.** With Overwrite, a list's files get the same names each run. With Number, they get the next free numbers. With Error, it stops at one that's there.
- **Delimiter and Padding** are shown whatever If Exists is, as a list uses them.
- **One image** is saved as before.
- **The outputs.** Path, Folder and File Name are the first file's, and Paths every file's, in the list's order. For an empty list, Paths is `[]` and the others are empty.

Saving a thousand small pictures takes about a second.

## Barcodes

**Barcode** makes a text into a code's picture, and **Read Barcode** finds the codes in one. Both are built on [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) (`barcodes.py`, over the `make_barcode` and `read_barcodes` operations).

- **Format ids.** A format's id is its name in snake case (`qr_code`, `code_128`, `ean_13`). They're written out in `barcodes.py`, so a new zxing can't rename one. A code read in a format Barcode doesn't make (rMQR, DataBar, MaxiCode) is named the same way from zxing's name.
- **Formats made.** Barcode makes QR Code (the default), Micro QR Code, Data Matrix, Aztec, PDF417, Code 128, Code 39, Code 93, EAN-13, EAN-8, UPC-A, UPC-E, ITF and Codabar.
- **The editor's own QR codes**, such as setup's authenticator link (`QrCode.svelte`), are drawn in the browser and stay so.

| Node | Does |
|---|---|
| **Barcode** | Text, Format, Error Correction, Scale, Quiet Zone, Show Text, Colour, Background → Image, in any of the formats above. Error Correction (Medium) is QR's and Micro QR's, which has no High; Scale (8, up to 64) is the pixels of each module, a linear code 50 times as tall; Show Text, the linear codes', prints the text under the bars from Scale 2. A two-colour PNG, black on white by default, its background left out when transparent. What a format can't hold, such as letters in an EAN, fails the node with zxing's reason |
| **Read Barcode** | Image, Format → Text, Format, Codes, Count: every code found, turned any way, light on dark too; Text and Format the first's, empty when there's none, and Codes each one's text, format and box (`x`, `y`, `width`, `height` in pixels). Format (Any) reads only that one, which is quicker. A photo is read turned as its EXIF says, so the boxes match the picture shown, and a transparent one over white. A UPC-A's text has a 0 in front, the EAN-13 it is, and Any names it `ean_13`; a UPC-E's is given expanded. Not cached, as Image Info isn't |

- **Too big.** A code too big for JIG to keep at its Scale (past Pillow's 89 megapixels) fails before it's drawn, saying the Scale that fits.
- **What's read.** Read Barcode reads only the formats JIG reads, as Image Info does.
- **Timings.** Making a code takes about 1 ms. The largest JIG keeps, a full QR code at Scale 51 (9,435 pixels square), takes 0.7 s and 0.45 GB. Reading a 24-megapixel photo takes up to 2.5 s with Any, and 0.5 s with one format, off the engine's event loop.
