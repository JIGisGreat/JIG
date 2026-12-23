# Editing images

> Status: **Implemented**. `engine/jig/nodes/image/`, `image_edits.py`, `image_colour.py`, `image_compose.py`, `image_channels.py`.

The nodes that change an image are Blender's compositor's: transforms that crop, turn, flip and scale; colour nodes that change brightness, hue, white balance and the rest; and compositing nodes that blend images, set alpha and split and join channels. Each takes an image and gives a new reference. Save Image keeps it. This page covers all three. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Transforms

Blender's compositor's Transform nodes, in Media › Transform (`nodes/image/transform.py`), over the `crop_image`, `rotate_image`, `flip_image` and `scale_image` operations (`image_edits.py`). The Image Viewer shows what they give, as it shows any result ([editors/image-viewer.md](../../editors/image-viewer.md)).

| Node | Does |
|---|---|
| **Crop** | Image, X, Y, Width, Height, Alpha Crop → Image: the rectangle whose bottom-left corner is X, Y, counted from the image's bottom-left as Blender counts, Width and Height 0 to the edge, kept within the image. Alpha Crop keeps the size and makes the rest transparent |
| **Rotate** | Image, Degrees, Expand, Interpolation → Image: turned about its centre, clockwise as Blender turns. The canvas keeps its size, cutting the corners off, unless Expand grows it to hold the whole image; where it's empty it's transparent |
| **Flip** | Image, Axis → Image: X mirrors left and right, Y top and bottom, X & Y both |
| **Scale** | Image, Space, X, Y, Interpolation → Image: Relative multiplies the width by X and the height by Y; Absolute makes it X by Y pixels, a 0 keeping the shape from the other |

Interpolation is Blender's Nearest, Bilinear (the default) or Bicubic. Bilinear and Bicubic average what a smaller image covers.

- **As stored, or in linear light.** A crop, a flip and a quarter turn move the pixels as they are. Any other angle, and a scale, are filtered in floating point. A picture's sRGB is made linear and its colour premultiplied by its alpha first, as Blender's compositor works. So black and white scaled together are sRGB's middle grey (188), not 128, and a coloured edge beside a clear one keeps its colour.
- **Kept as it came.** An EXR stays an EXR of its channels and depth (half or float), its values past 1 and below 0 kept. Any other picture becomes a PNG of its channels, eight bits a channel or a grey's sixteen, turned first as its EXIF says, losing nothing. Saving it as JPEG is Save Image's job. An image gains an alpha channel where it's made transparent, except a sixteen-bit grey, which is black there instead.
- **Not cached,** as Image Info isn't: an image can be a path to a file that changes.
- **Blender's coordinates,** as the Image Viewer's Sample has them. Media's Transform instead counts from the top-left and turns counter-clockwise, as FFmpeg does ([nodes/media/README.md](../../nodes/media/README.md)).

**Timings.** A 24-megapixel photo takes 0.4 s to crop, 0.9 s to flip or turn a quarter, 0.8 s to scale by half, and 3 s to turn by any other angle or to scale by 1.5 (to 54 megapixels), most of it writing the PNG. A 4K EXR of four half channels takes 0.5 to 3.3 s for the same. A result past the pixels JIG keeps (Pillow's 89 megapixels, an EXR's twice that) is refused before it's made.

## Colour

Blender's compositor's colour nodes, in Media › Colour (`nodes/image/colour.py`), over the `*_image` operations of `image_colour.py`, with Blender's formulas. Each takes an image and gives a new reference, as the [transforms](#transforms) do. At its defaults it leaves the image as it is (the same reference).

| Node | Does |
|---|---|
| **Brightness/Contrast** | Image, Brightness, Contrast → Image: each from -100 to 100. Brightness adds light, a hundredth of white a step; Contrast spreads colours from the middle, 100 leaving only black and white |
| **Hue/Saturation/Value** | Image, Hue, Saturation, Value, Factor → Image: Hue turns every hue round the wheel (0.5 none, 0 and 1 a half turn); Saturation and Value multiply, so Saturation 0 is grey |
| **White Balance** | Image, Temperature, Tint, Factor → Image: the white of the light the image was lit by, made neutral, so 3200 K cools a photo taken under lamps. Blender's Color Balance by White Point, its Output Blender's neutral, 6500 K and Tint 10 |
| **Exposure** | Image, Exposure → Image: times 2 to the power of its stops |
| **Gamma** | Image, Gamma → Image: colour above 0 raised to Gamma; above 1 darkens the midtones |
| **Invert** | Image, Factor, Invert Colour, Invert Alpha → Image: each 1 minus itself |
| **RGB Curves** | Curve, Image, Factor, Black Level, White Level → Image: each channel made 0 at Black Level and 1 at White Level (colours, made linear), then put through its own curve (R, G, B) and the combined one (C) after it, as Blender's compositor does. Film-like tone puts only the highest and lowest channels through C, the middle kept in proportion, so hues stay. The curve is edited on the node in Blender's widget ([../nodes/input-widgets.md](../nodes/input-widgets.md#curves)) |
| **Levels** | Image, Channel → Mean, Std Dev, Minimum, Maximum: measures, changing nothing. Channel is Combined, Red, Green, Blue or Luminance; Combined and Luminance are both Rec.709's luminance, as Blender's default configuration has them |

Factor mixes the change with the image, 0 none and 1 all, as Blender's Fac does.

RGB Curves refuses a Curve given by a link or an agent that isn't a curve mapping (none of its keys, a channel it hasn't, a channel that isn't a list of points), rather than reading it as straight lines.

- **In linear light,** as Blender's compositor works, so its numbers mean what Blender's do. A picture's sRGB is made linear first and made back after, clipped to what it holds. An EXR's values are used as stored, past 1 and below 0. So sRGB's 188 is half light: Exposure -1 makes it 137, Invert leaves it nearly as it is, and Levels on black and white squares gives a mean of 0.5.
- **Colour only.** R, G and B, or a grey's Y, are changed. Alpha (except for Invert Alpha) and any other channel are kept.
  - An EXR's colour is changed premultiplied, as Blender's nodes take it. A picture's is changed straight, so a half-clear edge changes as the opaque part does.
  - A grey stays grey. But White Balance, and RGB Curves whose channels differ, make it RGB, and a sixteen-bit grey eight-bit, as Pillow writes no deeper RGB.
- **Kept and not cached** as the transforms are: an EXR stays an EXR of its channels and depth, and any other picture becomes a PNG.

**Timings.** A 24-megapixel photo takes 0.6 s for Exposure or Invert, 0.7 s for Brightness/Contrast, 0.9 s for White Balance, 1.2 s for Gamma, and 1.8 s for Hue/Saturation/Value and RGB Curves (2.3 s Film-like). That's before reading it and writing the PNG (up to 3 s for a noisy one). Levels measures one in 0.4 s.

## Compositing

Blender's compositor's nodes for putting images together and taking them apart, in Media › Mix (`nodes/image/compose.py`). They're over the `mix_image`, `alpha_over_image`, `set_alpha_image`, `separate_colour_image` and `combine_colour_image` operations (`image_compose.py`, `image_channels.py`), with Blender's formulas, in linear light as the [colour nodes](#colour) are. Each gives a new reference, or the first image as it is when it changes nothing (Factor 0).

| Node | Does |
|---|---|
| **Mix Image** | Blend, Use Alpha, Clamp, Factor, Mask, A, B → Image: B blended onto A by Blender's Mix's blend modes, Mix, Darken, Multiply, Colour Burn, Lighten, Screen, Colour Dodge, Add, Overlay, Soft Light, Linear Light, Difference, Exclusion, Subtract, Divide, Hue, Saturation, Colour and Value. Use Alpha scales the factor by B's alpha, Clamp keeps the colour from 0 to 1, and A's alpha is kept |
| **Alpha Over** | Convert Premultiplied, Premultiplied, Factor, Mask, Background, Foreground → Image: the foreground over the background by its alpha. Its colour is taken as premultiplied, as a picture's is once read; Convert Premultiplied takes it as straight, for an EXR stored so, and Premultiplied goes between the two |
| **Set Alpha** | Mode, Image, Alpha, Mask → Image: Apply Mask multiplies the alpha by Alpha, Replace Alpha makes it that. An image without alpha gains it, a sixteen-bit grey becoming eight-bit, as a PNG's sixteen-bit grey takes none here |
| **Separate Colour** | Mode, YCbCr Mode, Image → Red, Green, Blue, Alpha: each channel a grey image, in RGB, HSV, HSL, YCbCr (ITU 601, ITU 709 or JPEG) or YUV, the outputs named by the Mode (Hue, Saturation, Value…), as Blender names them ([../nodes/menus-and-panels.md](../nodes/menus-and-panels.md#names-a-menu-gives)) |
| **Combine Colour** | Mode, YCbCr Mode, Red, Green, Blue, Alpha → Image: the channels made one image in the Mode's colour model, at least one given; one not given is 0, and Alpha 1. A colour image given as a channel is averaged |

- **Placed as Blender places them.** The first image (A, the Background, Set Alpha's Image, Combine Colour's first channel given) is the canvas: the result has its size. The others are laid on it by their centres, unscaled, cut where they're larger and clear where they don't reach.
- **A Mask** scales the Factor, or Set Alpha's Alpha, pixel by pixel. Its colour is averaged, as Blender makes a colour a number, and premultiplied, so its clear parts count as 0. It's 0 where it doesn't reach. Separate Colour's Alpha makes a cut-out's shape a mask.
- **What's made.** An EXR given makes an EXR, the pictures with it made linear and premultiplied, in half floats. Otherwise it's a PNG of the canvas's channels, gaining colour if it was grey and another image isn't. Mix and Set Alpha change a picture's colour straight and an EXR's premultiplied, as the colour nodes do. Alpha Over composites premultiplied.
- **Channels.** A picture's channel is a sixteen-bit grey PNG, holding its value in linear light as a grey picture does, so Combine Colour gives an eight-bit picture back exactly. YUV's U and V, which go below 0, are float EXRs, and an EXR's channels are EXRs of its depth. Combine Colour makes an eight-bit picture, with alpha only when Alpha is given.

**Timings.** A 24-megapixel photo takes about 0.8 s to mix, 1.1 s for Overlay or Alpha Over, 1 s for Set Alpha, 2 to 3.5 s for Hue, Saturation, Colour and Value, 0.1 s to separate as RGB (4 s as HSV) and 1.8 s to combine. That's before reading it and writing the PNG (2.5 to 3.5 s, and 6 s for Separate Colour's four sixteen-bit greys).
