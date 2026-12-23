"""Read Annotations, Write Annotations and Draw Annotations: an image's annotation layers, as the
Image Viewer draws them (docs/editors/annotations.md#on-an-image), over the `read_annotations`,
`write_annotations` and `draw_annotations` operations. Not cached, as the layers change outside
the run."""

from ...node import Input, Node, Output, node
from .read import IMAGE

ANNOTATED = (
    f"{IMAGE}. A file's layers are kept by its path and a reference's by its id, so give the "
    "path of a file annotated in the Image Viewer, not Load Image's reference to it"
)
LAYERS = (
    "The annotation layers, bottom first, as Read Annotations gives them: a list of objects, each "
    'with "name", "colour" (hex, such as "#00D3F3"), "thickness" (1 to 10 pixels), "opacity" '
    '(0 to 1), "hidden" (true or false) and "strokes", each stroke a list of numbers, X then Y '
    "for each point, in the image's pixels, X from the left and Y from the bottom"
)


def _image() -> Input:
    return Input("image", description=ANNOTATED)


@node(
    "image.read_annotations",
    label="Read Annotations",
    category="Image",
    cache=False,
    icon="lucide:pencil-line",
    search=("annotate", "marks", "notes", "strokes", "drawing", "layers"),
)
class ReadAnnotations(Node):
    """An image's annotation layers, as drawn in the Image Viewer: each with its name, colour,
    thickness, opacity, whether it's hidden, and its strokes, each a list of X and Y numbers in
    the image's pixels, Y from the bottom. An empty list when it has none."""

    image = _image()
    layers = Output("json", name="Layers")

    async def run(self, image: str) -> dict:
        return {"layers": self.ctx.ops.read_annotations(image, self.ctx.cause)}


@node(
    "image.write_annotations",
    label="Write Annotations",
    category="Image",
    side_effects="Changes an image's annotations",
    icon="lucide:pencil",
    search=("annotate", "marks", "notes", "strokes", "draw", "layers", "mark up"),
)
class WriteAnnotations(Node):
    """Replace an image's annotation layers, all of them, as the Image Viewer keeps them, never
    in its pixels: a name used twice is made unique (Note.001), and what a layer
    leaves out is its default (colour #00D3F3, thickness 3, opacity 1, shown). An empty list
    removes them. Outputs the image, to go on from."""

    image = _image()
    layers = Input("json", name="Layers", description=LAYERS)
    out = Output("image", id="image", name="Image")

    async def run(self, image: str, layers: object) -> dict:
        return {"image": self.ctx.ops.write_annotations(image, layers, self.ctx.cause)}


@node(
    "image.draw_annotations",
    label="Draw Annotations",
    category="Image",
    cache=False,
    icon="lucide:brush",
    search=("annotate", "burn in", "marks", "strokes", "flatten", "layers", "overlay"),
)
class DrawAnnotations(Node):
    """Draw annotation layers into an image's pixels, as the Image Viewer shows them: the shown
    layers, the last on top, each stroke with round ends at its layer's thickness in pixels, the
    layer faded by its opacity. With Layers left unlinked, the image's own layers. A grey image
    is made colour; an EXR stays one, drawn in linear light, and any other picture is a PNG."""

    image = _image()
    layers = Input(
        "json",
        name="Layers",
        default="",
        description=f"{LAYERS}. Empty: the image's own layers",
    )
    out = Output("image", id="image", name="Image")

    async def run(self, image: str, layers: object) -> dict:
        return {"image": await self.ctx.ops.draw_annotations(image, layers, self.ctx.cause)}
