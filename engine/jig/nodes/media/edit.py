"""Trim, Speed, Transform, Concatenate and Filter: steps added to Media, or Media joined, encoded
when it's saved."""

from typing import Any

from ...media import FLIP_AXES, TRANSFORMS, concatenate, trim
from ...media import Invalid as Unworkable
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from .inputs import media_input, recipe, step

SCALE_CROP = ("operation", ["scale", "crop"])


@node(
    "media.trim",
    label="Trim",
    category="Media",
    icon="lucide:scissors",
    search=("cut", "clip", "ffmpeg", "start", "end", "video", "audio"),
)
class Trim(Node):
    """Keep only part of Media, from Start to End in seconds, video and sound together. A
    trim after another counts from where that one starts. Nothing is encoded until Save Media,
    which seeks straight to Start rather than reading what's before it."""

    media = media_input()
    start = Input(float, min=0.0, step=1.0, description="Seconds from the start")
    end = Input(float, min=0.0, step=1.0, description="Seconds from the start; 0 is to the end")
    out = Output("media", id="media", name="Media")

    def run(self, media: Any, start: float, end: float) -> dict:
        try:
            cut = trim(start, end)
        except Unworkable as e:
            raise Invalid(str(e)) from e
        return {"media": step(self, media, cut)}


@node(
    "media.speed",
    label="Speed",
    category="Media",
    icon="lucide:gauge",
    search=("fast", "slow", "motion", "timelapse", "tempo", "ffmpeg", "video", "audio"),
)
class Speed(Node):
    """Play Media faster or slower by Factor: 2 is twice as fast and half as long, 0.5 half as
    fast. Video and sound together, the sound keeping its pitch; the frame rate stays, so frames
    are dropped or shown twice. A trim after it counts in the new time."""

    media = media_input()
    factor = Input(
        float,
        default=1.0,
        min=0.01,
        max=100.0,
        soft_max=4.0,
        step=0.25,
        description="How much faster: 2 twice as fast, 0.5 half as fast",
    )
    out = Output("media", id="media", name="Media")

    def run(self, media: Any, factor: float) -> dict:
        return {"media": step(self, media, {"op": "speed", "factor": factor})}


@node(
    "media.transform",
    label="Transform",
    category="Media",
    icon="lucide:crop",
    search=("scale", "resize", "crop", "rotate", "flip", "mirror", "ffmpeg", "video"),
)
class Transform(Node):
    """Change Media's picture: Scale it to a size, Crop it to a rectangle, Rotate it
    counter-clockwise by degrees (90, 180 and 270 turn the frame; other angles keep its size,
    with black in the corners), or Flip it. Sound passes through. Nothing is encoded until Save
    Media, so several Transforms are one encode."""

    media = media_input()
    operation = Input("enum", options=TRANSFORMS, default="scale", description="What to do")
    width = Input(
        int,
        min=0,
        soft_max=3840,
        description="Pixels. Scale: the new width, 0 keeping the shape from Height. Crop: the "
        "width kept, 0 to the right edge",
        usage_by_menu=SCALE_CROP,
    )
    height = Input(
        int,
        min=0,
        soft_max=2160,
        description="Pixels. Scale: the new height, 0 keeping the shape from Width. Crop: the "
        "height kept, 0 to the bottom edge",
        usage_by_menu=SCALE_CROP,
    )
    x = Input(
        int,
        name="X",
        min=0,
        description="Crop: the left edge, in pixels from the left",
        usage_by_menu=("operation", "crop"),
    )
    y = Input(
        int,
        name="Y",
        min=0,
        description="Crop: the top edge, in pixels from the top",
        usage_by_menu=("operation", "crop"),
    )
    angle = Input(
        float,
        default=90.0,
        step=90.0,
        description="Degrees, counter-clockwise; negative turns clockwise",
        usage_by_menu=("operation", "rotate"),
    )
    axis = Input(
        "enum",
        options=FLIP_AXES,
        default="x",
        description="x mirrors left and right, y top and bottom, xy both",
        usage_by_menu=("operation", "flip"),
    )
    out = Output("media", id="media", name="Media")

    def run(
        self,
        media: Any,
        operation: str,
        width: int,
        height: int,
        x: int,
        y: int,
        angle: float,
        axis: str,
    ) -> dict:
        change = {
            "scale": {"op": "scale", "width": width, "height": height},
            "crop": {"op": "crop", "x": x, "y": y, "width": width, "height": height},
            "rotate": {"op": "rotate", "angle": angle},
            "flip": {"op": "flip", "axis": axis},
        }.get(operation)
        if change is None:
            raise Invalid(
                "Operation is scale, crop, rotate or flip, not {operation}",
                operation=repr(operation),
            )
        return {"media": step(self, media, change)}


@node(
    "media.concatenate",
    label="Concatenate",
    category="Media",
    icon="lucide:list-video",
    search=("join", "append", "combine", "merge", "sequence", "ffmpeg", "video", "audio"),
)
class Concatenate(Node):
    """Media end to end, in its links' order, as one: each part fitted to the first video's
    size (its shape kept, with black bars) and frame rate, with black for a part that has no
    video and silence for one with no sound. Nothing is encoded until Save Media."""

    media = Input(
        "media",
        name="Media",
        multi=True,
        description="The parts, in order: Media nodes' Media or media files' paths",
    )
    out = Output("media", id="media", name="Media")

    def run(self, media: list[Any]) -> dict:
        parts = [recipe(self, m) for m in media if m not in (None, "")]
        try:
            return {"media": concatenate(parts)}
        except Unworkable as e:
            raise Invalid(str(e)) from e


@node(
    "media.filter",
    label="Filter",
    category="Media",
    icon="lucide:sliders-horizontal",
    search=("ffmpeg", "filtergraph", "vf", "af", "effect", "blur", "colour", "video", "audio"),
)
class Filter(Node):
    """FFmpeg's own filters, for what has no node: Video and Audio are each a chain of filters
    as on FFmpeg's command line after -vf and -af, separated by commas (eq=brightness=0.1,
    hue=s=0, or highpass=f=200), added to the video or the sound in turn; empty leaves it as
    it is. Only filters that read and write no files are taken (not movie, subtitles, lut3d or
    metadata). FFmpeg says when one is wrong, at Save Media. Changing timing here (setpts)
    isn't known to the steps after it."""

    media = media_input()
    video = Input(str, description="Video filters, as after -vf; empty for none")
    audio = Input(str, description="Sound filters, as after -af; empty for none")
    out = Output("media", id="media", name="Media")

    def run(self, media: Any, video: str, audio: str) -> dict:
        return {"media": step(self, media, {"op": "filter", "video": video, "audio": audio})}
