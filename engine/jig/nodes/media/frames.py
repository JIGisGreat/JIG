"""Images to Video and Extract Frames: Media from pictures, and pictures from Media."""

from typing import Any

from ...images import image_id
from ...media import FRAME_FORMATS, FRAME_MODES, FRAME_RATE
from ...node import Input, Node, Output, Panel, node
from ..common import FOLDER, RELATIVE, progress, timeout
from .inputs import media_input, recipe


@node(
    "media.images_to_video",
    label="Images to Video",
    category="Media",
    cache=False,
    icon="lucide:images",
    search=("image sequence", "pictures", "frames", "slideshow", "timelapse", "ffmpeg", "video"),
)
class ImagesToVideo(Node):
    """Pictures as Media, a picture a frame at Frame Rate, for Save Media to encode: Images in
    their order (paths, or pictures such as VAE Decode's Images, a video's frames), or with none
    given, every picture in Folder by name, numbers as numbers (frame2 before frame10). Each is
    fitted to the first's size, its shape kept, with black bars."""

    images = Input(
        "json",
        default=[],
        description="A list of pictures in order, their paths (.png, .jpg, .webp…), such as Load "
        "Folder's Contents, or images, such as VAE Decode's; empty to use Folder's",
    )
    folder = Input(
        str,
        subtype="dir_path",
        description=f"A folder of pictures, used when Images is empty. {RELATIVE}",
    )
    frame_rate = Input(
        float,
        default=FRAME_RATE,
        min=0.01,
        max=1000.0,
        soft_max=60.0,
        description="Pictures a second",
    )
    media = Output("media", name="Media")

    def run(self, images: Any, folder: str, frame_rate: float) -> dict:
        if not images and str(folder or "").strip():
            images = self.ctx.ops.media_pictures(self.ctx.path(folder), self.ctx.cause)
        if isinstance(images, str):
            images = [images]
        if isinstance(images, list):
            # A picture made in a run (`image:<id>`) is its file in the cache.
            images = [
                self.ctx.ops.image_file(p) if isinstance(p, str) and image_id(p) else p
                for p in images
            ]
        return {"media": recipe(self, {"images": images or [], "frame_rate": frame_rate})}


@node(
    "media.extract_frames",
    label="Extract Frames",
    category="Media",
    side_effects="Writes files",
    icon="lucide:image-down",
    slow=True,
    search=("frames", "thumbnail", "still", "screenshot", "image sequence", "ffmpeg", "video"),
    panels=(Panel("advanced", "Advanced"),),
)
class ExtractFrames(Node):
    """Save Media's frames as pictures with FFmpeg, its steps all in the same run, progress on
    the node: One Frame at Time seconds, Every Nth Frame (1 is every frame), or At a Rate of
    frames a second. File names them as an image sequence's are: the last run of #s is
    the number, from 1 and as wide as the run (frame_#### is frame_0001.png, frame_0002.png…),
    and a name without one has four digits added, except for One Frame. Format gives the
    extension. Outputs the pictures' paths in order, their folder and how many."""

    media = media_input()
    mode = Input("enum", options=FRAME_MODES, default="rate", description="Which frames")
    time = Input(
        float,
        min=0.0,
        step=1.0,
        description="Seconds from the start",
        usage_by_menu=("mode", "one"),
        context="media",
    )
    every = Input(
        int,
        default=10,
        min=1,
        soft_max=100,
        description="Keep one frame in this many: 1 every frame, 10 the 1st, 11th, 21st…",
        usage_by_menu=("mode", "every"),
    )
    rate = Input(
        float,
        default=1.0,
        min=0.01,
        soft_max=30.0,
        description="Frames a second: 1 a frame a second, 0.1 one every 10 seconds",
        usage_by_menu=("mode", "rate"),
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="frame_####",
        subtype="file_path",
        folder="folder",
        description="The pictures' name inside Folder: #s are the number (frame_#### is "
        "frame_0001.png); Format gives the extension",
    )
    format = Input("enum", options=FRAME_FORMATS, default="png", description="The kind of picture")
    quality = Input(
        int,
        default=90,
        min=0,
        max=100,
        description="JPEG and WebP: 0 smallest, 100 best",
        usage_by_menu=("format", ["jpg", "webp"]),
    )
    overwrite = Input(
        bool,
        default=True,
        description="Replace pictures already there; off, one there is an error and none are saved",
        panel="advanced",
    )
    timeout = timeout("FFmpeg", 0.0, panel="advanced")
    paths = Output("json", description="The pictures' paths, in order")
    folder_out = Output(str, id="folder", name="Folder")
    count = Output(int)

    async def run(
        self,
        media: Any,
        mode: str,
        time: float,
        every: int,
        rate: float,
        folder: str,
        file: str,
        format: str,
        quality: int,
        overwrite: bool,
        timeout: float,
    ) -> dict:
        saved = await self.ctx.ops.extract_frames(
            media,
            folder,
            file,
            mode=mode,
            time=time,
            every=every,
            rate=rate,
            format=format,
            quality=quality,
            overwrite=overwrite,
            timeout=timeout,
            on_progress=progress(self),
            cause=self.ctx.cause,
        )
        where = saved[0].parent if saved else self.ctx.path(folder)
        return {"paths": [str(p) for p in saved], "folder": str(where), "count": len(saved)}
