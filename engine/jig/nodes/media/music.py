"""Music (docs/ai/models/sound-and-3d.md#making-music): Load Music Model gives a small description
of ACE-Step 1.5's three files, and Generate Music makes music of a caption and lyrics with them on
PyTorch's worker, giving it as Media."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...operations.music import (
    ANY_LANGUAGE,
    KEY_OPTIONS,
    LANGUAGE_OPTIONS,
    LONGEST,
    SHORTEST,
)
from ...suggest import suggestions
from ..common import MODEL_FILE, model_files, progress


@suggestions("music_models")
async def music_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await model_files(ops, "music_models")


@node(
    "media.load_music_model",
    label="Load Music Model",
    category="Media",
    cache=False,
    icon="lucide:box",
    search=("ace-step", "acestep", "text to music", "song", "music generation"),
)
class LoadMusicModel(Node):
    """ACE-Step 1.5's three files from ACE-Step/Ace-Step1.5 as a Music Model for Generate
    Music: its music model (the acestep-v15-turbo folder's model.safetensors), its text encoder
    (Qwen3-Embedding-0.6B's model.safetensors) and its VAE (the vae folder's
    diffusion_pytorch_model.safetensors). Loaded when it first runs, one at a time; the silence
    latent it needs is downloaded then too."""

    model = Input(str, suggest="music_models", description=MODEL_FILE.format(folder="music_models"))
    text_encoder = Input(
        str, suggest="text_encoders", description=MODEL_FILE.format(folder="text_encoders")
    )
    vae = Input(
        str, id="vae", name="VAE", suggest="vae", description=MODEL_FILE.format(folder="vae")
    )
    music_model = Output("music_model")

    async def run(self, model: str, text_encoder: str, vae: str) -> dict:
        return {"music_model": await self.ctx.ops.music_model(model, text_encoder, vae)}


@node(
    "media.generate_music",
    label="Generate Music",
    category="Media",
    slow=True,
    icon="lucide:music",
    search=("ace-step", "text to music", "song", "compose", "lyrics", "music generation"),
)
class GenerateMusic(Node):
    """Music made by ACE-Step 1.5 from a Caption and Lyrics, as Media (a 48 kHz stereo WAV, for
    Save Media) and its length in Seconds. Lyrics are sung in Language, a section a line in
    brackets ([Verse], [Chorus]); empty is an instrumental. BPM 0 and Key Any leave them to the
    model. The same Seed makes the same music; 0 picks one at random, and the music is still
    cached."""

    music_model = Input("music_model", description="From Load Music Model")
    caption = Input(
        str,
        multiline=True,
        description="The music: its genre, instruments, voice and mood (a warm indie pop "
        "ballad with piano and soft female vocals)",
    )
    lyrics = Input(
        str,
        multiline=True,
        description="What's sung, with its sections in brackets ([Verse], [Chorus]); empty for "
        "an instrumental",
    )
    language = Input(
        "enum",
        options=LANGUAGE_OPTIONS,
        default=ANY_LANGUAGE,
        description="The language the lyrics are sung in, a code (en); unknown for any",
    )
    duration = Input(
        float,
        default=30.0,
        min=SHORTEST,
        max=LONGEST,
        description=f"How long it is, in seconds: {SHORTEST} to {LONGEST}",
    )
    bpm = Input(int, name="BPM", default=0, min=0, max=300, description="Beats a minute; 0 for any")
    key = Input(
        "enum",
        options=KEY_OPTIONS,
        default="",
        description="Its key, a note and major or minor (C major, F# minor); empty for any",
        context="music",
    )
    seed = Input(int, default=0, min=0, description="The seed; 0 for a random one")
    media = Output("media", id="media", name="Media")
    seconds = Output(float, id="seconds", name="Seconds")

    async def run(
        self,
        music_model: dict,
        caption: str,
        lyrics: str,
        language: str,
        duration: float,
        bpm: int,
        key: str,
        seed: int,
    ) -> dict:
        show = progress(self)

        def step(i: int, n: int, doing: str) -> None:
            if doing == "making":
                show(i / n * 0.8 if n else None, Message("Step {i} of {n}", i=i, n=n))
            else:
                show(0.8 + i / n * 0.2 if n else None, Message("Decoding {i} of {n}", i=i, n=n))

        return await self.ctx.ops.generate_music(
            music_model, caption, lyrics, duration, bpm, key, language, seed, step
        )
