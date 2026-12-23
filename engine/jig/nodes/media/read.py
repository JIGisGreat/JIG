"""Media Info and Load Media."""

from ...node import Input, Node, Output, node
from ..common import RELATIVE

PATH = f"A video, sound or picture file. {RELATIVE}"


@node(
    "media.info",
    label="Media Info",
    category="Media",
    cache=False,
    icon="lucide:file-video",
    search=("ffprobe", "probe", "duration", "length", "resolution", "codec", "video", "audio"),
)
class MediaInfo(Node):
    """What a video, sound or picture file holds, read by FFprobe: its length in seconds, its
    video's width and height (as shown, a phone's turned as it says) and frame rate, its codecs,
    its sound's sample rate and channels, and its bit rate. Streams is a list with an object for
    each stream: index, type (video, audio, subtitle…), codec, and width, height and frame_rate
    for video or sample_rate and channels for audio; Tags are the file's own (title, artist…).
    Outputs are 0 or empty for what the file hasn't, such as Width for a song."""

    path = Input(str, subtype="file_path", description=PATH)
    duration = Output(float, description="Seconds")
    width = Output(int)
    height = Output(int)
    frame_rate = Output(float, description="Frames a second")
    frames = Output(int, description="How many frames, or about how many when the file doesn't say")
    video_codec = Output(str, description="Such as h264, hevc, av1 or vp9; empty with no video")
    audio_codec = Output(str, description="Such as aac, opus or mp3; empty with no sound")
    sample_rate = Output(int)
    channels = Output(int)
    bit_rate = Output(int, description="Bits a second, the whole file's")
    streams = Output("json")
    tags = Output("json")

    async def run(self, path: str) -> dict:
        found = await self.ctx.ops.media_info(path, self.ctx.cause)
        for internal in ("pixel_format", "format", "video_duration"):
            found.pop(internal, None)
        return found


@node(
    "media.load",
    label="Load Media",
    category="Media",
    cache=False,
    icon="lucide:file-video",
    search=("ffmpeg", "video", "audio", "sound", "movie", "open", "import"),
)
class LoadMedia(Node):
    """A video or sound file as Media, for Trim, Transform and Save Media to work on; nothing is
    read but what FFprobe checks. Its first video stream and first sound stream are what's
    used."""

    path = Input(str, subtype="file_path", description=PATH)
    media = Output("media", name="Media")

    async def run(self, path: str) -> dict:
        return {"media": await self.ctx.ops.load_media(path, self.ctx.cause)}
