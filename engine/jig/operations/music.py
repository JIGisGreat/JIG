"""Making music (docs/ai/models/sound-and-3d.md#making-music): Load Music Model describes ACE-Step
1.5's three files, its music model in `music_models/`, its text encoder in `text_encoders/` and its
VAE in `vae/`, as the image loaders describe theirs. Generate Music readies each on JIG's connection
in turn, as a step of making a picture is readied (its `silence_latent.pt` downloaded the first
time, pinned), and asks PyTorch's worker for the caption and lyrics read, the music made from them
in eight steps, and its latent made sound, a 48 kHz stereo WAV kept in the cache's `music/`, swept
as images are once nothing names it."""

from __future__ import annotations

import asyncio
import functools
import random
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import mcp, provenance, web
from ..runtimes import hub
from ..runtimes.pytorch import music_parts
from ..runtimes.pytorch.serving.languages import LANGUAGES
from .base import Invalid, OperationsBase, Unavailable
from .part_kinds import _part, _remove

FAMILY = "ACE-Step 1.5"
ENCODER = "Qwen3 0.6B"
# The languages ACE-Step's lyrics are sung in (its `VALID_LANGUAGES`), named as Whisper's are,
# and "unknown" for any.
SUNG = [
    "ar",
    "az",
    "bg",
    "bn",
    "ca",
    "cs",
    "da",
    "de",
    "el",
    "en",
    "es",
    "fa",
    "fi",
    "fr",
    "he",
    "hi",
    "hr",
    "ht",
    "hu",
    "id",
    "is",
    "it",
    "ja",
    "ko",
    "la",
    "lt",
    "ms",
    "ne",
    "nl",
    "no",
    "pa",
    "pl",
    "pt",
    "ro",
    "ru",
    "sa",
    "sk",
    "sr",
    "sv",
    "sw",
    "ta",
    "te",
    "th",
    "tl",
    "tr",
    "uk",
    "ur",
    "vi",
    "yue",
    "zh",
]
ANY_LANGUAGE = "unknown"
# Any's label is a language's, as the key's Any (docs/architecture/i18n/keys.md#keys).
LANGUAGE_OPTIONS: list[tuple[str, str] | tuple[str, str, str]] = [
    (ANY_LANGUAGE, "Any", "music")
] + sorted(((code, name) for code, name in LANGUAGES if code in SUNG), key=lambda c: c[1])
# The keys the metas take, a note and major or minor; "" for any.
NOTES = [
    ("C", "C"), ("C#", "C♯"), ("Db", "D♭"), ("D", "D"), ("Eb", "E♭"), ("E", "E"), ("F", "F"),
    ("F#", "F♯"), ("Gb", "G♭"), ("G", "G"), ("Ab", "A♭"), ("A", "A"), ("Bb", "B♭"), ("B", "B"),
]  # fmt: skip
# Any's label is a key's, as translated (docs/architecture/i18n/keys.md#keys).
KEY_OPTIONS: list[tuple[str, str] | tuple[str, str, str]] = [("", "Any", "music")] + [
    (f"{n} {mode}", f"{label} {mode}") for mode in ("major", "minor") for n, label in NOTES
]
KEYS = {o[0] for o in KEY_OPTIONS}
# ACE-Step's bounds: 10 seconds to 10 minutes, 30 to 300 beats a minute (0 for any).
SHORTEST, LONGEST = 10, 600
SLOWEST, FASTEST = 30, 300
MOST_CAPTION, MOST_LYRICS = 2000, 4096
INSTRUMENTAL = "[Instrumental]"
STEPS = 8
# What the sweep looks for in what's kept: a WAV's path ends in it.
MUSIC = "music/"


class MusicOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _step: Callable[..., Awaitable[Any]]
    _into: Callable[[], str]
    _tensor: Callable[[Any, str], str]
    _sweep_unused: Callable[..., Awaitable[int]]

    @functools.cached_property
    def music(self) -> mcp.Clips:
        """Generate Music's sound, in the cache, swept as images are."""
        return mcp.Clips(self.paths.cache / "music")

    async def music_model(self, model: str, text_encoder: str, vae: str) -> dict[str, Any]:
        """Load Music Model: ACE-Step 1.5's music model `model` (in `music_models/`), its text
        encoder (Qwen3 Embedding 0.6B, in `text_encoders/`) and its VAE (in `vae/`), each
        described as the image loaders describe theirs; nothing is loaded until Generate Music
        needs it."""
        found = {
            "model": await self.image_part("music_models", model),
            "text_encoder": await self.image_part("text_encoders", text_encoder),
            "vae": await self.image_part("vae", vae),
        }
        for part, family, what in (
            (found["text_encoder"], ENCODER, "Qwen3 Embedding 0.6B"),
            (found["vae"], FAMILY, "ACE-Step 1.5's VAE"),
        ):
            if part["family"] != family:
                raise Invalid(
                    "{file} is {family}: ACE-Step 1.5 takes {what}",
                    file=part["file"],
                    family=part["family"],
                    what=what,
                )
        return found

    async def generate_music(
        self,
        model: Any,
        caption: str,
        lyrics: str = "",
        seconds: float = 30.0,
        bpm: int = 0,
        key: str = "",
        language: str = ANY_LANGUAGE,
        seed: int = 0,
        on_step: Callable[[int, int, str], None] = lambda i, n, doing: None,
    ) -> dict[str, Any]:
        """Generate Music: music of `caption` (its style, instruments and mood) singing `lyrics`
        in `language` (empty for an instrumental), `seconds` long at `bpm` in `key`, the same
        each time for the same `seed` (0 for a random one), as Media (a 48 kHz stereo WAV in the
        cache) and its length in `seconds`; says each step and each piece decoded as it's
        done, `doing` being `making` or `decoding`."""
        parts = self._music_parts(model)
        caption, lyrics = str(caption or "").strip(), str(lyrics or "").strip()
        self._check_music(caption, lyrics, seconds, bpm, key, language, seed)
        body = {
            "caption": caption,
            "lyrics": lyrics or INSTRUMENTAL,
            "language": language,
            "bpm": int(bpm),
            "key": key,
            "seconds": float(seconds),
            "into": self._into(),
        }
        silence = await self._silence()
        encoder, net, vae = parts["text_encoder"], parts["model"], parts["vae"]
        asked = {**body, "encoder": encoder["file"]}
        done = await self._step(
            encoder,
            "/music_prompt",
            1,
            lambda: self.pytorch.run("/music_prompt", asked),
        )
        frames = int(float(seconds) * 25)
        made = {
            "model": net["file"],
            "prompt": self._tensor("tensor:" + done["prompt"], "conditioning"),
            "seconds": float(seconds),
            "seed": int(seed) or random.randrange(1, 2**31),
            "steps": STEPS,
            "silence": str(silence),
            "into": body["into"],
        }
        done = await self._step(
            net,
            "/music",
            frames,
            lambda: self.pytorch.stream("/music", made, lambda i, n: on_step(i, n, "making")),
        )
        folder = self.paths.tmp / f"music-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        heard = {
            "vae": vae["file"],
            "latent": self._tensor("tensor:" + done["latent"], "latent"),
            "seconds": float(seconds),
            "into": str(folder),
        }
        try:
            done = await self._step(
                vae,
                "/music_decode",
                1,
                lambda: self.pytorch.stream(
                    "/music_decode", heard, lambda i, n: on_step(i, n, "decoding")
                ),
            )
            data = await asyncio.to_thread(Path(done["sound"]).read_bytes)
            # Said so in it (docs/architecture/safeguards/generated-media.md).
            mark = provenance.Made("made", (provenance.model_name(net["file"]),))
            data = await asyncio.to_thread(provenance.stamped, data, mark)
            kept = await asyncio.to_thread(self.music.put, data, "audio/wav")
            return {"media": str(kept), "seconds": round(float(done["seconds"]), 2)}
        finally:
            await asyncio.to_thread(_remove, folder)

    async def _silence(self) -> Path:
        """ACE-Step's `silence_latent.pt` in the cache's `ace-step/`, downloaded from the hub the
        first time and checked against its SHA-256."""
        path = self.paths.cache / "ace-step" / "silence_latent.pt"
        if path.is_file():
            return path
        try:
            await hub.pinned(
                self.environ(),
                music_parts.REPO,
                music_parts.REVISION,
                music_parts.SILENCE,
                music_parts.SILENCE_SHA256,
                path,
            )
        except web.WebError as e:
            raise Unavailable(
                "ACE-Step's silence latent couldn't be downloaded: {error}", error=str(e)
            ) from e
        except ValueError:
            raise Unavailable(
                "ACE-Step's silence latent downloaded isn't the one JIG pins: try again"
            ) from None
        return path

    @staticmethod
    def _music_parts(value: Any) -> dict[str, dict[str, Any]]:
        if not isinstance(value, dict) or not all(
            isinstance(value.get(k), dict) for k in ("model", "text_encoder", "vae")
        ):
            raise Invalid("That isn't a music model: link one from Load Music Model")
        return {
            "model": _part(value["model"], "music_models"),
            "text_encoder": _part(value["text_encoder"], "text_encoders"),
            "vae": _part(value["vae"], "vae"),
        }

    @staticmethod
    def _check_music(
        caption: str, lyrics: str, seconds: float, bpm: int, key: str, language: str, seed: int
    ) -> None:
        if not caption:
            raise Invalid("Describe the music in Caption: its style, instruments and mood")
        if len(caption) > MOST_CAPTION:
            raise Invalid("Caption is at most {most} characters", most=f"{MOST_CAPTION:,}")
        if len(lyrics) > MOST_LYRICS:
            raise Invalid("Lyrics are at most {most} characters", most=f"{MOST_LYRICS:,}")
        if not SHORTEST <= float(seconds) <= LONGEST:
            raise Invalid(
                "Duration is {shortest} to {longest} seconds", shortest=SHORTEST, longest=LONGEST
            )
        if bpm and not SLOWEST <= int(bpm) <= FASTEST:
            raise Invalid(
                "BPM is 0 (any) or {slowest} to {fastest}", slowest=SLOWEST, fastest=FASTEST
            )
        if key not in KEYS:
            raise Invalid("Key is a note and major or minor (C major), not {key}", key=repr(key))
        if language != ANY_LANGUAGE and language not in SUNG:
            raise Invalid(
                "Language is unknown or one of ACE-Step's codes ({codes}…), not {language}",
                codes=", ".join(SUNG[:5]),
                language=repr(language),
            )
        if not 0 <= seed < 2**64:  # as torch takes it
            raise Invalid("Seed is 0 (random) to {most}", most=f"{2**64 - 1:,}")

    async def sweep_music(self) -> int:
        """Delete the music Generate Music made that nothing has used for an hour."""
        return await self._sweep_unused(self.music, MUSIC)
