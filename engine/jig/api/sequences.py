"""Endpoints: sequences (docs/nodes/sequences.md), an `.otio` file made, read, edited and made
Media. Thin adapters over `Operations` (docs/architecture/operations/README.md); the Video Sequencer
(F40d) edits through them."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop, op


class NewSequence(BaseModel):
    folder: str = ""
    file: str = "sequence.otio"
    name: str = ""
    frame_rate: float = 24.0
    width: int = 0
    height: int = 0
    if_exists: str = "error"


class SequenceChange(BaseModel):
    path: str
    changes: dict[str, Any] = {}


class StripAdd(BaseModel):
    path: str
    kind: str = "file"
    source: str = ""
    colour: str = "#808080"
    sound: bool = True
    channel: int = 1
    frame: int = 0
    length: int = 0
    offset: int = 0
    name: str = ""


class StripChange(BaseModel):
    path: str
    strips: list[str]
    move: int = 0
    channels: int = 0
    changes: dict[str, Any] = {}


class Ids(BaseModel):
    path: str
    ids: list[str]


class StripSplit(BaseModel):
    path: str
    strips: list[str] = []
    frame: int


class TransitionAdd(BaseModel):
    path: str
    strips: list[str]
    length: int = 24


class TransitionChange(BaseModel):
    path: str
    transitions: list[str]
    changes: dict[str, Any] = {}


class MarkerAdd(BaseModel):
    path: str
    name: str = ""
    frame: int = 0
    colour: str = "red"


class MarkerChange(BaseModel):
    path: str
    markers: list[str]
    move: int = 0
    changes: dict[str, Any] = {}


class SequenceExport(BaseModel):
    path: str
    format: str = "otio"
    folder: str = ""
    file: str = ""
    if_exists: str = "error"


class MarkerRun(BaseModel):
    path: str
    marker: str


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.post("/api/sequences")
    def new_sequence(body: NewSequence) -> dict:
        return op(
            ops.new_sequence,
            body.folder,
            body.file,
            title=body.name,
            frame_rate=body.frame_rate,
            width=body.width,
            height=body.height,
            if_exists=body.if_exists,
        )

    @app.get("/api/sequences/info")
    def sequence_info(path: str) -> dict:
        return op(ops.sequence_info, path)

    @app.get("/api/sequences/media")
    def sequence_media(path: str, frame_rate: float = 24.0) -> dict:
        """The sequence as Media, to play or save: JIG's, or another editor's list."""
        return op(ops.load_sequence, path, frame_rate)

    @app.post("/api/sequences/export")
    def export_sequence(body: SequenceExport) -> dict:
        """The sequence as an edit decision list (docs/nodes/sequences.md#edit-decision-lists)."""
        return op(
            ops.export_sequence,
            body.path,
            body.format,
            body.folder,
            body.file,
            if_exists=body.if_exists,
        )

    @app.patch("/api/sequences")
    async def change_sequence(body: SequenceChange) -> dict:
        return await aop(ops.change_sequence, body.path, body.changes)

    @app.post("/api/sequences/strips")
    async def add_strip(body: StripAdd) -> dict:
        fields = body.model_dump(exclude={"path", "kind", "source"})
        return await aop(ops.add_strip, body.path, body.kind, body.source, **fields)

    @app.patch("/api/sequences/strips")
    async def change_strips(body: StripChange) -> dict:
        return await aop(
            ops.change_strips,
            body.path,
            body.strips,
            move=body.move,
            channels=body.channels,
            changes=body.changes,
        )

    @app.post("/api/sequences/strips/remove")
    async def remove_strips(body: Ids) -> dict:
        return await aop(ops.remove_strips, body.path, body.ids)

    @app.post("/api/sequences/strips/split")
    async def split_strips(body: StripSplit) -> dict:
        return await aop(ops.split_strips, body.path, body.strips, body.frame)

    @app.post("/api/sequences/transitions")
    async def add_transition(body: TransitionAdd) -> dict:
        return await aop(ops.add_transition, body.path, body.strips, body.length)

    @app.patch("/api/sequences/transitions")
    async def change_transitions(body: TransitionChange) -> dict:
        return await aop(ops.change_transitions, body.path, body.transitions, body.changes)

    @app.post("/api/sequences/transitions/remove")
    async def remove_transitions(body: Ids) -> dict:
        return await aop(ops.remove_transitions, body.path, body.ids)

    @app.post("/api/sequences/markers")
    async def add_marker(body: MarkerAdd) -> dict:
        return await aop(ops.add_marker, body.path, body.name, body.frame, body.colour)

    @app.patch("/api/sequences/markers")
    async def change_markers(body: MarkerChange) -> dict:
        return await aop(
            ops.change_markers,
            body.path,
            body.markers,
            move=body.move,
            changes=body.changes,
        )

    @app.post("/api/sequences/markers/remove")
    async def remove_markers(body: Ids) -> dict:
        return await aop(ops.remove_markers, body.path, body.ids)

    @app.post("/api/sequences/markers/run")
    async def run_marker(body: MarkerRun) -> dict:
        """Playback passed a marker that runs a workflow
        (docs/editors/timeline.md#markers-that-run-workflows)."""
        return {"run": op(ops.run_marker, body.path, body.marker)}
