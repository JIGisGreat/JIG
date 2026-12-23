"""Transcribing and speaking (docs/ai/models/sound-and-3d.md#transcribing, #speaking): Load Speech
Model describes a file in `speech_models/` as the image loaders describe theirs. Transcribe Audio
has FFmpeg make Media's sound (a recipe or a file, docs/nodes/media/README.md) a 16 kHz mono WAV in
a folder of its own, readies the model on JIG's connection as a step of making a picture is
readied, and asks PyTorch's worker for the words said, with when each segment of them starts and
ends; dictation hears a recording from the browser the same way, by the default speech model.
Speak Text asks it for text said in a voice, downloaded the first time it's used, and
keeps the WAV in the cache's `spoken/`, swept as images are once nothing names it; reading aloud
speaks the same way, by the default voice model. A voice note is a recording from the browser saved
by Save Media and heard by dictation's model, its words saved beside it."""

from __future__ import annotations

import asyncio
import datetime
import functools
import random
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import mcp, media, provenance, web
from ..runtimes import hub
from ..runtimes.pytorch import voices
from ..runtimes.pytorch.serving.languages import CODES
from .base import Cause, Invalid, OperationsBase, Unavailable
from .part_kinds import _part, _remove

# What the sound is made for Whisper: its rate, and the samples a window of it holds, for its
# working memory.
RATE = 16000
WINDOW = 30 * RATE
# Transcribe Audio's Language when it's told from the sound.
DETECT = "auto"
# What the sweep looks for in what's kept, to keep speech a run or an area still names: its
# file's path ends in it.
SPOKEN = "spoken/"
# The most text Speak Text says at once, in characters.
MOST_TEXT = 20_000
# The largest recording dictation takes: 15 minutes of the 16 kHz mono WAV the editor sends.
MOST_RECORDING = 32 * 1024 * 1024
# The largest voice note: an hour of the compressed sound the browser records, with room.
MOST_NOTE = 128 * 1024 * 1024


class SpeechOps(OperationsBase):
    # `ValueOps'`, `GenerateOps'` and `MediaOps'`.
    default_models: Callable[..., dict[str, str]]
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _step: Callable[..., Awaitable[Any]]
    _probed: Callable[..., Awaitable[dict[str, dict[str, Any]]]]
    _sweep_unused: Callable[..., Awaitable[int]]
    # `MediaOps'` and `FileOps'`.
    save_media: Callable[..., Awaitable[tuple[Path, str]]]
    write_file: Callable[..., Path]

    async def speech_model(self, file: str) -> dict[str, Any]:
        """Load Speech Model's description of speech model `file`
        (`whisper-large-v3-turbo.safetensors`, or `speech_models/…`); nothing is loaded until
        Transcribe Audio needs it."""
        return await self.image_part("speech_models", file)

    async def transcribe_audio(
        self,
        model: Any,
        sound: Any,
        language: str = DETECT,
        on_second: Callable[[int, int], None] = lambda i, n: None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Transcribe Audio: what's said in Media `sound` (its sound, after its steps), heard by
        speech model `model` in `language` (a code, `en`, or `auto` to tell it from the first 30
        seconds), as `text`, its `segments` (`{start, end, text}`, in seconds) and the
        `language` it was heard in; says each second as it's reached. With no `model`, the
        default speech model's (Preferences › AI › Default Models)."""
        if model is None:
            model = await self.speech_model(self._speech_file())
        part = _part(model, "speech_models")
        if str(part.get("family") or "").startswith("Phonon"):
            raise Invalid(
                "{file} is Phonon, which speaks: transcribe with Whisper", file=part["file"]
            )
        language = (language or DETECT).strip().lower()
        if language != DETECT and language not in CODES:
            raise Invalid(
                "Language is auto or one of Whisper's codes ({codes}…), not {language}",
                codes=", ".join(CODES[:5]),
                language=repr(language),
            )
        folder = self.paths.tmp / f"speech-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            wav = await self._sound(sound, folder, cause)
            body = {
                "model": part["file"],
                "sound": str(wav),
                "language": "" if language == DETECT else language,
            }
            done = await self._step(
                part,
                "/transcribe",
                WINDOW,
                lambda: self.pytorch.stream("/transcribe", body, on_second),
            )
            return {k: done[k] for k in ("text", "segments", "language")}
        finally:
            await asyncio.to_thread(_remove, folder)

    async def dictate(self, recording: bytes, language: str = DETECT) -> dict[str, Any]:
        """Dictation (docs/editors/window/status-bar.md#dictation): a recording from the browser's
        microphone (a WAV, or anything FFmpeg reads) heard as Transcribe Audio hears Media, by the
        default speech model (Preferences › AI › Default Models), as its `text` and the `language`
        it was heard in."""
        file = self._speech_file()
        if not recording:
            raise Invalid("The recording is empty")
        if len(recording) > MOST_RECORDING:
            raise Invalid("A recording is at most {most} MB", most=MOST_RECORDING // (1024 * 1024))
        model = await self.speech_model(file)
        folder = self.paths.tmp / f"dictation-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            path = folder / "recording"
            await asyncio.to_thread(path.write_bytes, recording)
            heard = await self.transcribe_audio(model, str(path), language)
        finally:
            await asyncio.to_thread(_remove, folder)
        return {"text": heard["text"].strip(), "language": heard["language"]}

    def _voice_file(self) -> str:
        file = self.default_models()["voice"]
        if not file:
            raise Invalid(
                "There's no default voice model: choose a Phonon in Preferences › AI › "
                "Default Models"
            )
        return file

    def _speech_file(self) -> str:
        file = self.default_models()["speech"]
        if not file:
            raise Invalid(
                "There's no default speech model: choose a Whisper in Preferences › AI › "
                "Default Models"
            )
        return file

    async def save_voice_note(
        self, recording: bytes, folder: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """A voice note (docs/editors/file-browser/previews.md#voice-notes): a recording from the
        browser's microphone (anything FFmpeg reads) saved into `folder` by Save Media as an M4A
        named for when it was made (`Voice note 2026-11-23 14.05.m4a`, numbered when that or
        its transcript's name is taken), then heard by the default speech model and its words
        saved beside it in a `.txt` of the same name. Returns the two files' paths and the
        `text`. The sound is kept if it can't be heard, and the error says so."""
        file = self._speech_file()
        if not recording:
            raise Invalid("The recording is empty")
        if len(recording) > MOST_NOTE:
            raise Invalid("A voice note is at most {most} MB", most=MOST_NOTE // (1024 * 1024))
        model = await self.speech_model(file)
        where = self.path(folder) if folder.strip() else self.paths.files
        stem = datetime.datetime.now().strftime("Voice note %Y-%m-%d %H.%M")
        name, n = stem, 1
        while (where / f"{name}.m4a").exists() or (where / f"{name}.txt").exists():
            n += 1
            name = f"{stem} {n}"
        scratch = self.paths.tmp / f"note-{uuid.uuid4().hex[:8]}"
        scratch.mkdir(parents=True, exist_ok=True)
        try:
            source = scratch / "recording"
            await asyncio.to_thread(source.write_bytes, recording)
            sound, _ = await self.save_media(
                str(source),
                str(where),
                f"{name}.m4a",
                container="m4a",
                if_exists="error",
                cause=cause,
                scratch_input=source,  # JIG's own, so read for a token too
            )
        finally:
            await asyncio.to_thread(_remove, scratch)
        try:
            heard = await self.transcribe_audio(model, str(sound), cause=cause)
        except (Invalid, Unavailable) as e:
            raise Unavailable(
                "{name} is saved, but couldn't be heard: {error}", name=sound.name, error=str(e)
            ) from e
        text = heard["text"].strip()
        words = self.write_file(where / f"{name}.txt", text + "\n", overwrite=False, cause=cause)
        return {"sound": str(sound), "transcript": str(words), "text": text}

    async def _sound(self, value: Any, folder: Path, cause: Cause | None = None) -> Path:
        """Media's sound as a 16 kHz mono WAV in `folder`, made by FFmpeg, from none of JIG's
        own files for a run or an agent."""
        env = self._program_env()
        wav = folder / "sound.wav"
        plan: media.Plan | None = None
        try:
            recipe = media.recipe(value, self.paths.files)
            infos = await self._probed(recipe, env, cause)
            if not any(i.get("audio_codec") for i in infos.values()):
                name = media.title(recipe)
                raise Invalid("{name} has no sound to transcribe", name=name)
            plan = await media.plan(
                recipe, infos, wav, wav, env, extra=f"-ar {RATE} -ac 1 -sample_fmt s16"
            )
            await media.encode(plan, env, folder)
        except (media.Invalid, ValueError) as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        finally:
            for path in plan.scratch if plan else []:
                path.unlink(missing_ok=True)
        return wav

    # ── Speaking ─────────────────────────────────────────────────────────────

    @functools.cached_property
    def spoken(self) -> mcp.Clips:
        """Speak Text's sound, in the cache, swept as images are."""
        return mcp.Clips(self.paths.cache / "spoken")

    async def speak_text(
        self,
        model: Any,
        text: str,
        voice: str = voices.DEFAULT,
        seed: int = 0,
        on_piece: Callable[[int, int], None] = lambda i, n: None,
    ) -> dict[str, Any]:
        """Speak Text: `text` said by speech model `model` in `voice` (a key of
        `voices.VOICES`, `easton`), the same each time for the same `seed` (0 for a random one),
        as Media (a 24 kHz mono WAV in the cache) and its length in `seconds`; says each piece
        as it's spoken. With no `model`, the default voice model's (Preferences › AI › Default
        Models)."""
        if model is None:
            model = await self.speech_model(self._voice_file())
        part = _part(model, "speech_models")
        if not str(part.get("family") or "").startswith("Phonon"):
            raise Invalid(
                "{file} is Whisper, which transcribes: speak with Phonon", file=part["file"]
            )
        text = str(text or "").strip()
        if not text:
            raise Invalid("There's no text to speak")
        if len(text) > MOST_TEXT:
            raise Invalid("Text is at most {most} characters at a time", most=f"{MOST_TEXT:,}")
        if voice not in voices.IDS:
            raise Invalid(
                "Voice is one of Phonon's ({names}…), not {voice}",
                names=", ".join(list(voices.IDS)[:5]),
                voice=repr(voice),
            )
        if not 0 <= seed < 2**64:  # as torch takes it
            raise Invalid("Seed is 0 (random) to {most}", most=f"{2**64 - 1:,}")
        heard = await self._voice(voice)
        folder = self.paths.tmp / f"speak-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            body = {
                "model": part["file"],
                "text": text,
                "voice": str(heard),
                "seed": int(seed) or random.randrange(1, 2**31),
                "into": str(folder),
            }
            done = await self._step(
                part, "/speak", 1, lambda: self.pytorch.stream("/speak", body, on_piece)
            )
            data = await asyncio.to_thread(Path(done["sound"]).read_bytes)
            # Said so in it (docs/architecture/safeguards/generated-media.md).
            mark = provenance.Made("made", (provenance.model_name(part["file"]),))
            data = await asyncio.to_thread(provenance.stamped, data, mark)
            kept = await asyncio.to_thread(self.spoken.put, data, "audio/wav")
            return {"media": str(kept), "seconds": round(float(done["seconds"]), 2)}
        finally:
            await asyncio.to_thread(_remove, folder)

    async def read_aloud(self, text: str, voice: str = "") -> dict[str, Any]:
        """Reading aloud (docs/editors/chat/composer.md#reading-aloud): `text` said as Speak Text
        says it, by the default voice model (Preferences › AI › Default Models) in `voice` (a key of
        `voices.VOICES`; empty for Phonon's default), as its Media and `seconds`."""
        return await self.speak_text(None, text, voice or voices.DEFAULT)

    async def _voice(self, key: str) -> Path:
        """A voice's file in the cache's `voices/`, downloaded from the hub the first time and
        checked against its SHA-256."""
        found = voices.IDS[key]
        path = self.paths.cache / "voices" / f"{found}.safetensors"
        if path.is_file():
            return path
        try:
            await hub.pinned(
                self.environ(),
                voices.REPO,
                voices.REVISION,
                f"voices/{found}.safetensors",
                voices.SHA256[found],
                path,
            )
        except web.WebError as e:
            raise Unavailable(
                "The voice {name} couldn't be downloaded: {error}",
                name=voices.NAMES[key],
                error=str(e),
            ) from e
        except ValueError:
            raise Unavailable(
                "The voice {name} downloaded isn't the one JIG pins: try again",
                name=voices.NAMES[key],
            ) from None
        return path

    async def sweep_spoken(self) -> int:
        """Delete the speech Speak Text made that nothing has used for an hour."""
        return await self._sweep_unused(self.spoken, SPOKEN)
