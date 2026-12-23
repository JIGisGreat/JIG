"""The preprocessors (docs/ai/models/controlnets.md#preprocessing): Canny, Line Art, Soft Edge and
Scribble make a picture into the kind a ControlNet was trained on, white lines on black, and
Estimate Pose its people's stick figures, on PyTorch's worker."""

from ...node import Input, Node, Output, node
from .read import IMAGE

RESOLUTION = (
    "The shorter side the model sees the picture at, rounded to 8: more is finer and slower"
)


@node(
    "image.canny",
    label="Canny",
    category="Image",
    icon="lucide:scan-line",
    search=("edges", "edge detection", "controlnet", "preprocessor", "outline"),
)
class Canny(Node):
    """A picture's edges by OpenCV's Canny, as a grey picture of its size, white edges on black,
    as a Canny ControlNet takes them."""

    image = Input("image", description=IMAGE)
    low = Input(
        int,
        default=100,
        min=0,
        max=1000,
        name="Low Threshold",
        description="How sharp a change continues an edge: less gives longer edges",
    )
    high = Input(
        int,
        default=200,
        min=0,
        max=1000,
        name="High Threshold",
        description="How sharp a change starts an edge: less gives more edges",
    )
    out = Output("image", id="edges", name="Edges")

    async def run(self, image: str, low: int, high: int) -> dict:
        return {"edges": await self.ctx.ops.canny(image, low, high, cause=self.ctx.cause)}


@node(
    "image.line_art",
    label="Line Art",
    category="Image",
    slow=True,
    icon="lucide:pen-line",
    search=("lineart", "sketch", "drawing", "controlnet", "preprocessor", "outline"),
)
class LineArt(Node):
    """A picture drawn as lines by informative-drawings' model, as a grey picture of its size,
    white lines on black, as a Line Art ControlNet takes them. Its model, 17 MB, is downloaded
    the first time it's used."""

    image = Input("image", description=IMAGE)
    coarse = Input(bool, description="Bolder, fewer lines, from its coarse model")
    resolution = Input(
        int,
        default=512,
        min=64,
        max=2048,
        description=RESOLUTION,
    )
    out = Output("image", id="lines", name="Lines")

    async def run(self, image: str, coarse: bool, resolution: int) -> dict:
        return {
            "lines": await self.ctx.ops.line_art(image, coarse, resolution, cause=self.ctx.cause)
        }


@node(
    "image.soft_edge",
    version=2,
    label="Soft Edge",
    category="Image",
    slow=True,
    icon="lucide:feather",
    search=("hed", "softedge", "edges", "controlnet", "preprocessor"),
)
class SoftEdge(Node):
    """A picture's soft edges by HED, as a grey picture of its size, white edges on
    black, as a Soft Edge ControlNet takes them. Its model (HED's, 29 MB) is
    downloaded the first time it's used."""

    image = Input("image", description=IMAGE)
    safe = Input(
        bool,
        description="Faint edges left out and the rest in two shades, so the "
        "ControlNet follows less of the picture's noise",
    )
    resolution = Input(int, default=512, min=64, max=2048, description=RESOLUTION)
    out = Output("image", id="edges", name="Edges")

    async def run(self, image: str, safe: bool, resolution: int) -> dict:
        return {
            "edges": await self.ctx.ops.soft_edge(image, safe, resolution, cause=self.ctx.cause)
        }


@node(
    "image.scribble",
    version=2,
    label="Scribble",
    category="Image",
    slow=True,
    icon="lucide:signature",
    search=("scribble", "sketch", "doodle", "hed", "controlnet", "preprocessor"),
)
class Scribble(Node):
    """A picture's soft edges by HED thinned to lines of one width, as a grey picture
    of its size, white lines on black, as a Scribble ControlNet takes them. Its model is Soft
    Edge's, downloaded the first time it's used."""

    image = Input("image", description=IMAGE)
    resolution = Input(int, default=512, min=64, max=2048, description=RESOLUTION)
    out = Output("image", id="lines", name="Lines")

    async def run(self, image: str, resolution: int) -> dict:
        return {"lines": await self.ctx.ops.scribble(image, resolution, cause=self.ctx.cause)}


@node(
    "image.estimate_pose",
    label="Estimate Pose",
    category="Image",
    slow=True,
    icon="lucide:person-standing",
    search=("pose", "openpose", "dwpose", "skeleton", "keypoints", "controlnet", "preprocessor"),
)
class EstimatePose(Node):
    """The people in a picture by DWPose, drawn as OpenPose's stick figures on black at its size,
    as an OpenPose ControlNet takes them, and their points. Its two models, 351 MB, are
    downloaded the first time it's used."""

    image = Input("image", description=IMAGE)
    body = Input(bool, default=True, description="Draw each person's body")
    hands = Input(bool, default=True, description="Draw their hands' bones")
    face = Input(bool, default=True, description="Draw their faces' points")
    resolution = Input(
        int,
        default=512,
        min=64,
        max=2048,
        description="The shorter side of the picture the lines are as thick as ControlNet's "
        "on: less is thicker",
    )
    figure = Output("image", id="figure", name="Figure")
    pose = Output(
        "json",
        id="pose",
        name="Pose",
        description="Each person's points in the picture's pixels, as OpenPose's JSON: x, y "
        "and score, all 0 when unseen",
    )

    async def run(self, image: str, body: bool, hands: bool, face: bool, resolution: int) -> dict:
        return await self.ctx.ops.estimate_pose(
            image, body, hands, face, resolution, cause=self.ctx.cause
        )
