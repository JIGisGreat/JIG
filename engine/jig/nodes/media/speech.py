"""Speech (docs/ai/models/sound-and-3d.md#transcribing, #speaking): Load Speech Model gives a small
description of a file in `speech_models/`; Transcribe Audio runs Media's sound through Whisper on
PyTorch's worker, giving what's said, its segments with their times, and the language it was heard
in; and Speak Text says text in one of Phonon's voices, giving it as Media."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...runtimes.pytorch import voices
from ...runtimes.pytorch.serving.languages import LANGUAGES
from ...suggest import suggestions
from ..common import MODEL_FILE, model_files, progress
from .inputs import MEDIA

# Transcribe Audio's Language: told from the sound, or one of Whisper's.
LANGUAGE_OPTIONS = [("auto", "Detect"), *LANGUAGES]


@suggestions("speech_models")
async def speech_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await model_files(ops, "speech_models")


@suggestions("voices")
async def voice_names(settings: Any, ops: Any) -> list[dict[str, Any]]:
    """Speak Text's voices, for an agent's Voice (docs/editors/chat/composer.md#reading-aloud)."""
    return [{"value": k, "label": name} for k, name in voices.OPTIONS]


@node(
    "media.load_speech_model",
    label="Load Speech Model",
    category="Media",
    cache=False,
    icon="lucide:box",
    search=("whisper", "phonon", "speech to text", "text to speech", "speech recognition", "asr"),
)
class LoadSpeechModel(Node):
    """A speech model's file, as a Speech Model: Whisper for Transcribe Audio (any multilingual
    size, as Hugging Face's safetensors: openai/whisper-large-v3-turbo, or whisper-small for a
    computer without a GPU), or Phonon for Speak Text (gradium/phonon-31m-en). Loaded when it
    first runs."""

    file = Input(
        str, suggest="speech_models", description=MODEL_FILE.format(folder="speech_models")
    )
    speech_model = Output("speech_model")

    async def run(self, file: str) -> dict:
        return {"speech_model": await self.ctx.ops.speech_model(file)}


@node(
    "media.transcribe_audio",
    label="Transcribe Audio",
    category="Media",
    slow=True,
    icon="lucide:audio-lines",
    search=("speech to text", "transcribe", "dictation", "subtitles", "captions", "whisper"),
)
class TranscribeAudio(Node):
    """What's said in Media's sound (a sound or video file, or Media after its steps), as Text;
    Segments, a list of {start, end, text}, each when it's said in seconds from the start, for
    subtitles; and the Language it was heard in, as a code (en). Sound longer than 30 seconds is
    heard 30 seconds at a time, its progress on the node."""

    speech_model = Input(
        "speech_model",
        default={},
        description="From Load Speech Model; unlinked, the default speech model (Preferences › AI)",
    )
    media = Input("media", name="Media", description=MEDIA)
    language = Input(
        "enum",
        options=LANGUAGE_OPTIONS,
        default="auto",
        description="The language spoken: Detect tells it from the first 30 seconds",
    )
    text = Output(str, id="text", name="Text")
    segments = Output("json", id="segments", name="Segments")
    heard = Output(str, id="language", name="Language")

    async def run(self, speech_model: dict | None, media: Any, language: str) -> dict:
        show = progress(self)
        return await self.ctx.ops.transcribe_audio(
            speech_model or None,
            media,
            language,
            lambda i, n: show(i / n if n else None, Message("{i} s of {n} s", i=i, n=n)),
            self.ctx.cause,
        )


@node(
    "media.speak_text",
    label="Speak Text",
    category="Media",
    slow=True,
    icon="lucide:speech",
    search=("text to speech", "tts", "speak", "read aloud", "voice", "narrate", "phonon"),
)
class SpeakText(Node):
    """Text said aloud in English by Phonon in one of its voices, as Media (a 24 kHz WAV, for
    Save Media) and its length in Seconds. Numbers, amounts and dates are spelled out as
    they're said. Long text is said a sentence or two at a time, its progress on the node. The
    same Seed says it the same way; 0 picks one at random, and the speech is still cached."""

    speech_model = Input(
        "speech_model",
        default={},
        description="Phonon, from Load Speech Model; unlinked, the default voice model "
        "(Preferences › AI)",
    )
    text = Input(str, multiline=True, description="What to say, in English")
    voice = Input(
        "enum",
        options=voices.OPTIONS,
        default=voices.DEFAULT,
        description="Who says it: downloaded the first time it's used",
    )
    seed = Input(int, default=0, min=0, description="The seed; 0 for a random one")
    media = Output("media", id="media", name="Media")
    seconds = Output(float, id="seconds", name="Seconds")

    async def run(self, speech_model: dict | None, text: str, voice: str, seed: int) -> dict:
        show = progress(self)
        return await self.ctx.ops.speak_text(
            speech_model or None,
            text,
            voice,
            seed,
            lambda i, n: show(i / n if n else None, Message("{i} of {n}", i=i, n=n)),
        )
