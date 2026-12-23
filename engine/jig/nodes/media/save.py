"""Save Media: the one node that runs FFmpeg's encode."""

from typing import Any

from ...media import AUDIO_CODECS, FORMATS, HARDWARE, QUALITY, SPEEDS, VIDEO_CODECS
from ...node import Input, Node, Output, Panel, node
from ..common import FILE, FOLDER, if_exists_inputs, progress, saved, timeout
from .inputs import media_input


@node(
    "media.save",
    label="Save Media",
    category="Media",
    side_effects="Writes a file",
    icon="lucide:save",
    slow=True,
    search=("ffmpeg", "encode", "convert", "export", "render", "transcode", "video", "audio"),
    panels=(Panel("encoding", "Encoding"), Panel("advanced", "Advanced")),
)
class SaveMedia(Node):
    """Encode Media to a file with FFmpeg, its steps (Trim, Transform) all in one run, progress
    on the node. Container says what kind of file, and gives File its extension: MPEG-4 (.mp4),
    Matroska (.mkv), QuickTime (.mov), WebM, GIF, or for sound alone MP3, M4A, AAC, WAV, FLAC,
    Ogg or Opus; Same as Source keeps the source's, and From File Name uses File's own
    extension, as given (.m4v too). Auto codecs are the usual ones for it (H.264 and AAC in
    .mp4, VP9 and Opus in .webm); Hardware Auto uses a GPU's encoder when one works here, else
    the CPU. Copy keeps a stream as it is, which is quick but can't be transformed, and cuts at
    the keyframe before a Trim's Start. Outputs the file as Media, and its path, folder and
    name, and the video encoder used."""

    media = media_input()
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="output",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension is Container's, which replaces a media file's",
    )
    container = Input(
        "enum",
        options=FORMATS,
        default="mp4",
        description="The kind of file, which gives File its extension. file: File's own "
        "extension decides (clip.webm is WebM); source: the source's kind",
    )
    if_exists, delimiter, padding = if_exists_inputs()
    video_codec = Input(
        "enum",
        options=VIDEO_CODECS,
        default="auto",
        description="auto: the file's usual one; copy keeps it as it is; none leaves video out",
        panel="encoding",
    )
    audio_codec = Input(
        "enum",
        options=AUDIO_CODECS,
        default="auto",
        description="auto: the file's usual one; copy keeps it as it is; none leaves sound out",
        panel="encoding",
    )
    quality = Input(
        int,
        default=QUALITY,
        min=0,
        max=100,
        description="How good the video looks against how big the file is: 0 smallest, 100 "
        "best. 55 is FFmpeg's own default for H.264",
        panel="encoding",
    )
    speed = Input(
        "enum",
        name="Encoding Speed",
        options=SPEEDS,
        default="good",
        description="Slower makes a smaller file at the same Quality",
        panel="encoding",
    )
    hardware = Input(
        "enum",
        options=HARDWARE,
        default="auto",
        description="What encodes the video. auto: a GPU when one works here for the codec, "
        "else the CPU",
        panel="encoding",
    )
    extra = Input(
        str,
        name="Extra Arguments",
        description="More FFmpeg output options, as on its command line (-r 30, -b:a 320k), "
        "after Save Media's own so they win: encoding and stream options only, never inputs, "
        "filters or files (give Media a list to join, and use Filter). Empty for none",
        panel="advanced",
    )
    timeout = timeout("FFmpeg", 0.0, panel="advanced")
    out = Output("media", id="media", name="Media", description="The file saved")
    path = Output(str)
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)
    encoder = Output(
        str, description="FFmpeg's video encoder, such as libx264 or h264_nvenc; copy, or empty"
    )

    async def run(
        self,
        media: Any,
        folder: str,
        file: str,
        container: str,
        if_exists: str,
        delimiter: str,
        padding: int,
        video_codec: str,
        audio_codec: str,
        quality: int,
        speed: str,
        hardware: str,
        extra: str,
        timeout: float,
    ) -> dict:
        path, encoder = await self.ctx.ops.save_media(
            media,
            folder,
            file,
            container=container,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            video_codec=video_codec,
            audio_codec=audio_codec,
            quality=quality,
            speed=speed,
            hardware=hardware,
            extra=extra,
            timeout=timeout,
            on_progress=progress(self),
            cause=self.ctx.cause,
        )
        return {
            "media": {"source": str(path), "steps": []},
            **saved(path),
            "encoder": encoder,
        }
