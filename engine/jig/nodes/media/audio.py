"""Audio, Mix Audio and Replace Audio: Media's sound changed, or taken from other Media, encoded
when it's saved."""

from typing import Any

from ...media import AUDIO_OPERATIONS, LOUDNESS
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from .inputs import media_input, recipe, step

SOUND = (
    "The Media its sound comes from: a Media node's Media, or a sound or video file's path, "
    "relative paths starting in {files}"
)
START = "Seconds into Media where the sound starts; 0 at the start"


@node(
    "media.audio",
    label="Audio",
    category="Media",
    icon="lucide:volume-2",
    search=("volume", "loudness", "normalize", "fade", "mute", "silence", "ffmpeg", "sound"),
)
class Audio(Node):
    """Change Media's sound by its Operation: Volume multiplies it (2 twice as loud, 0.5 half);
    Normalize makes it as loud as Loudness says (EBU R128, in LUFS: -16 for speech and the web,
    -23 for broadcast), loud and quiet parts brought closer; Fade brings it up from silence over
    Fade In seconds and down to silence over the last Fade Out seconds; Mute silences it, keeping
    the track (Save Media's Audio Codec None leaves sound out). Video passes through."""

    media = media_input()
    operation = Input("enum", options=AUDIO_OPERATIONS, default="volume", description="What to do")
    volume = Input(
        float,
        default=1.0,
        min=0.0,
        soft_max=4.0,
        step=0.1,
        description="How much louder: 2 twice as loud, 0.5 half, 0 silent",
        usage_by_menu=("operation", "volume"),
    )
    loudness = Input(
        float,
        default=LOUDNESS,
        min=-70.0,
        max=-5.0,
        description="LUFS: -16 for speech and the web, -14 for music services, -23 broadcast",
        usage_by_menu=("operation", "normalize"),
    )
    fade_in = Input(
        float,
        default=1.0,
        min=0.0,
        step=0.5,
        description="Seconds the sound takes to come up from silence; 0 for none",
        usage_by_menu=("operation", "fade"),
    )
    fade_out = Input(
        float,
        default=1.0,
        min=0.0,
        step=0.5,
        description="Seconds the sound takes to go down to silence at the end; 0 for none",
        usage_by_menu=("operation", "fade"),
    )
    out = Output("media", id="media", name="Media")

    def run(
        self,
        media: Any,
        operation: str,
        volume: float,
        loudness: float,
        fade_in: float,
        fade_out: float,
    ) -> dict:
        change = {
            "volume": {"op": "volume", "volume": volume},
            "normalize": {"op": "normalize", "loudness": loudness},
            "fade": {"op": "fade", "in": fade_in, "out": fade_out},
            "mute": {"op": "mute"},
        }.get(operation)
        if change is None:
            raise Invalid(
                "Operation is volume, normalize, fade or mute, not {operation}",
                operation=repr(operation),
            )
        return {"media": step(self, media, change)}


@node(
    "media.mix_audio",
    label="Mix Audio",
    category="Media",
    icon="lucide:audio-lines",
    search=("music", "background", "overlay", "soundtrack", "amix", "ffmpeg", "sound"),
)
class MixAudio(Node):
    """Media with another's sound mixed into its own, such as music under a voice: from Start
    seconds, at Volume, for as long as Media lasts (cut there, or silence after it ends).
    Media's video is kept; the other's isn't used."""

    media = media_input()
    audio = Input("media", name="Audio", description=SOUND)
    volume = Input(
        float,
        default=1.0,
        min=0.0,
        soft_max=4.0,
        step=0.1,
        description="The added sound's volume: 1 as it is, 0.5 half",
    )
    start = Input(float, min=0.0, step=1.0, description=START)
    out = Output("media", id="media", name="Media")

    def run(self, media: Any, audio: Any, volume: float, start: float) -> dict:
        change = {"op": "mix_audio", "media": recipe(self, audio), "volume": volume, "start": start}
        return {"media": step(self, media, change)}


@node(
    "media.replace_audio",
    label="Replace Audio",
    category="Media",
    icon="lucide:replace",
    search=("dub", "soundtrack", "music", "swap", "voice", "ffmpeg", "sound"),
)
class ReplaceAudio(Node):
    """Media's video with another's sound instead of its own: from Start seconds, cut where
    Media ends. Silence where the sound isn't."""

    media = media_input()
    audio = Input("media", name="Audio", description=SOUND)
    start = Input(float, min=0.0, step=1.0, description=START)
    out = Output("media", id="media", name="Media")

    def run(self, media: Any, audio: Any, start: float) -> dict:
        change = {"op": "replace_audio", "media": recipe(self, audio), "start": start}
        return {"media": step(self, media, change)}
