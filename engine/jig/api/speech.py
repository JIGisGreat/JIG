"""Endpoints: dictation (docs/editors/window/status-bar.md#dictation), a recording from the
browser's microphone heard by the default speech model, voice notes
(docs/editors/file-browser/previews.md#voice-notes), one saved with its words, and reading aloud
(docs/editors/chat/composer.md#reading-aloud), text said by the default voice model. A thin adapter
over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .common import Engine, aop


class Said(BaseModel):
    text: str
    voice: str = ""


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.post("/api/speech/dictate")
    async def dictate(request: Request, language: str = "auto") -> dict:
        """What's said in the body, a recording (a 16 kHz mono WAV from the editor), as Transcribe
        Audio hears it with the default speech model: its text, and the language it was heard
        in, which the editor gives the next piece of the same recording."""
        return await aop(ops.dictate, await request.body(), language)

    @app.post("/api/speech/note")
    async def note(request: Request, folder: str = "") -> dict:
        """The body, a recording, saved into `folder` (the files folder when empty) as a voice
        note, an M4A, with what's said in it beside it as a `.txt`: their paths and the text."""
        return await aop(ops.save_voice_note, await request.body(), folder)

    @app.post("/api/speech/speak")
    async def speak(body: Said) -> FileResponse:
        """`text` said in `voice` (one of Speak Text's, empty for Phonon's default) by the
        default voice model, as a 24 kHz mono WAV."""
        done = await aop(ops.read_aloud, body.text, body.voice)
        return FileResponse(done["media"], media_type="audio/wav")
