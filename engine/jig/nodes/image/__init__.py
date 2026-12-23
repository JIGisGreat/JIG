"""Image nodes (docs/graph/images/image-nodes.md#nodes), in the Add menu's Media: an image passes as
a reference, `image:<id>`, to a file in the cache, and a path is an image too. Load Image reads a
file into the cache, Image Info says what one is, and Save Image writes one as a file, over the
`load_image`, `image_info` and `save_image` operations; Crop, Rotate, Flip and Scale change one, in
floating point when it is (`transform.py`, over `image_edits`), the colour nodes change and Levels
measures its colour (`colour.py`, over `image_colour`), and the compositing nodes put images
together and take them apart (`compose.py`, over `image_compose` and `image_channels`), and the
annotation nodes read, write and draw an image's annotation layers (`annotations.py`); Barcode
makes a code's picture and Read Barcode reads them (`barcodes.py`). Pillow reads and writes them,
so they work without the image runtime. The loaders and the steps that make a picture
(`loaders.py`, `generate.py`) run on it (docs/ai/models/generating-images.md), as Load Upscale
Model and Upscale Image do (`upscale.py`, docs/ai/models/editing-images.md#upscaling), the face
nodes (`faces.py`, docs/ai/models/editing-images.md#restoring-faces), the depth nodes (`depth.py`,
docs/ai/models/controlnets.md#estimating-depth), the background nodes (`background.py`,
docs/ai/models/editing-images.md#removing-backgrounds) and the segment nodes (`segment.py`,
docs/ai/models/editing-images.md#segmenting); Load ControlNet, Set Union ControlNet Type and Apply
ControlNet guide a picture by another, and Wan VACE to Video a video by control frames
(`controlnets.py`, docs/ai/models/controlnets.md#controlnets, #wan-vace), and Canny, Line Art, Soft
Edge, Scribble and Estimate Pose make the pictures they take (`preprocess.py`,
docs/ai/models/controlnets.md#preprocessing)."""

from . import (
    annotations,
    background,
    barcodes,
    colour,
    compose,
    controlnets,
    depth,
    faces,
    generate,
    loaders,
    preprocess,
    read,
    save,
    segment,
    transform,
    upscale,
)

MODULES = (
    read,
    save,
    transform,
    colour,
    compose,
    annotations,
    barcodes,
    loaders,
    generate,
    controlnets,
    upscale,
    faces,
    depth,
    preprocess,
    background,
    segment,
)
