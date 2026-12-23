"""ControlNets (docs/ai/models/controlnets.md#controlnets): Load ControlNet gives a small
description of a file in `controlnet/`, and Apply ControlNet gives a conditioning that carries it
with a picture to follow (its edges, depth or pose), which Sample reads, so the guiders and Sample
take it as any conditioning. Set Union ControlNet Type tells a Union ControlNet which type of
picture it's given. Wan VACE to Video is Wan 2.1 VACE's, a video's conditionings carrying its
control frames (docs/ai/models/video.md#wan-vace)."""

from typing import Any

from ...node import Input, Node, Output, node
from ...operations.controlnets import UNION_TYPES
from ...suggest import suggestions
from .generate import VIDEO_SIZE
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("controlnet")
async def controlnets(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "controlnet")


@node(
    "image.load_controlnet",
    label="Load ControlNet",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("controlnet", "control net", "canny", "depth", "pose", "guide"),
)
class LoadControlNet(Node):
    """A ControlNet's file (Stable Diffusion 1.5's or XL's, each for one kind of picture: edges,
    depth, pose…, or a Union for several, XL's or Z-Image's), as a ControlNet for Apply
    ControlNet. Loaded when Sample first needs it."""

    file = Input(str, suggest="controlnet", description=FILE.format(folder="controlnet"))
    controlnet = Output("controlnet", name="ControlNet")

    async def run(self, file: str) -> dict:
        return {"controlnet": await self.ctx.ops.controlnet(file)}


@node(
    "image.set_union_controlnet_type",
    label="Set Union ControlNet Type",
    category="Image",
    icon="lucide:tags",
    search=("controlnet", "union", "control type", "canny", "depth", "pose", "promax"),
)
class SetUnionControlNetType(Node):
    """A Union ControlNet (xinsir's for Stable Diffusion XL, trained on several types of picture)
    told which type Apply ControlNet will give it. Auto leaves it to tell from the picture."""

    controlnet = Input("controlnet", name="ControlNet", description="A Union ControlNet")
    type = Input(
        "enum",
        options=[(k, label) for k, (label, _) in UNION_TYPES.items()],
        default="auto",
        description="The type of picture it's given; Tile and Repaint only xinsir's ProMax takes",
    )
    out = Output("controlnet", id="controlnet", name="ControlNet")

    async def run(self, controlnet: dict, type: str) -> dict:
        return {"controlnet": self.ctx.ops.set_union_controlnet_type(controlnet, type)}


@node(
    "image.apply_controlnet",
    label="Apply ControlNet",
    category="Image",
    icon="lucide:spline-pointer",
    search=("controlnet", "control net", "canny", "depth", "pose", "guide", "structure"),
)
class ApplyControlNet(Node):
    """A Conditioning that makes the picture follow Image's structure (its edges, depth or pose,
    whichever the ControlNet was trained on), at Strength from Start to End of the steps; the
    picture is scaled to cover the latent. Chain them for more than one: they add up. For CFG
    Guider, apply it to the negative too. Z-Image's takes the
    picture as a latent, encoded by VAE."""

    conditioning = Input("conditioning", description="A prompt's conditioning, from Encode Prompt")
    controlnet = Input("controlnet", name="ControlNet", description="From Load ControlNet")
    image = Input(
        "image",
        description="What to follow, as the ControlNet takes it (edges white on black, a depth "
        "map). " + IMAGE,
    )
    vae = Input(
        "vae",
        default={},
        name="VAE",
        description="From Load VAE: the model's, for a ControlNet that takes the picture as a "
        "latent (Z-Image's); others don't use it",
    )
    strength = Input(
        float, default=1.0, min=0.0, max=10.0, description="How closely it's followed: 0 not at all"
    )
    start = Input(
        float,
        default=0.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How far through the steps it starts, from 0 (the first) to 1",
    )
    end = Input(
        float,
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How far through the steps it ends, from 0 to 1 (the last)",
    )
    out = Output("conditioning", id="conditioning", name="Conditioning")

    async def run(
        self,
        conditioning: str,
        controlnet: dict,
        image: str,
        vae: dict | None,
        strength: float,
        start: float,
        end: float,
    ) -> dict:
        made = await self.ctx.ops.apply_controlnet(
            conditioning, controlnet, image, strength, start, end, vae or None, cause=self.ctx.cause
        )
        return {"conditioning": made}


@node(
    "image.wan_vace_to_video",
    label="Wan VACE to Video",
    category="Image",
    slow=True,
    icon="lucide:clapperboard",
    search=("vace", "wan", "control video", "video to video", "pose video", "depth video"),
)
class WanVaceToVideo(Node):
    """A video that follows Control Frames (their edges, depth or poses, a picture a frame), for
    Wan 2.1 VACE: Positive and Negative carrying them, encoded by
    Wan 2.1's VAE at Strength, and an empty Latent of the video's size and length for Sample.
    Control Masks say where each frame is made (white) or kept (black); Reference Image is a
    picture the video takes its look from, which asks the user once whether a real person in it
    agreed. With none of the three, the conditionings are given as they are."""

    positive = Input("conditioning", description="A prompt's conditioning, from Encode Prompt")
    negative = Input(
        "conditioning",
        default="",
        description="The negative prompt's, for CFG Guider; empty for none",
    )
    vae = Input("vae", name="VAE", description="From Load VAE: Wan 2.1's")
    width = Input(int, default=832, min=16, max=8192, description=VIDEO_SIZE)
    height = Input(int, default=480, min=16, max=8192, description=VIDEO_SIZE)
    frames = Input(
        int,
        default=33,
        min=1,
        max=1025,
        description="How many, rounded to one more than a multiple of 4: 81 is 5 seconds at 16 a "
        "second",
    )
    batch_size = Input(int, default=1, min=1, max=64, description="How many videos")
    strength = Input(
        float, default=1.0, min=0.0, max=10.0, description="How closely it's followed: 0 not at all"
    )
    control_frames = Input(
        "json",
        default=[],
        description="A list of pictures in order, a frame each, such as a preprocessor's in a For "
        "Each: fewer than Frames are followed by grey (nothing to follow), more are left out",
    )
    control_masks = Input(
        "json",
        default=[],
        description="A list of pictures in order, a frame each: white where the video is made, "
        "black where Control Frames' is kept; empty for white throughout",
    )
    reference_image = Input(
        "image", default="", description="A picture the video takes its look from; empty for none"
    )
    out_positive = Output("conditioning", id="positive", name="Positive")
    out_negative = Output("conditioning", id="negative", name="Negative")
    latent = Output("latent")

    async def run(
        self,
        positive: str,
        negative: str | None,
        vae: dict,
        width: int,
        height: int,
        frames: int,
        batch_size: int,
        strength: float,
        control_frames: Any,
        control_masks: Any,
        reference_image: str | None,
    ) -> dict:
        # It keeps who's in it: asked, once the rest is checked, whether a real person there
        # agreed, once a picture.
        return await self.ctx.ops.wan_vace_to_video(
            positive,
            negative or None,
            vae,
            width,
            height,
            frames,
            batch_size,
            strength,
            control_frames,
            control_masks,
            reference_image or None,
            cause=self.ctx.cause,
            asked=lambda: self.ctx.ops.ask_likeness(reference_image or "", "reference", self.ctx),
        )
