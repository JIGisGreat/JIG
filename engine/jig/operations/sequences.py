"""Sequences (docs/nodes/sequences.md): an `.otio` file made, read, edited and made Media, over
`jig/sequences/`. Each edit reads the file, changes it whole and writes it back, one at a time
per file, logged and announced as files are, and gives the sequence as Sequence Info does."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import files, media, music, sequences
from ..media.recipes import PICTURES
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    Unavailable,
    _os_message,
    by_run_or_agent,
)

EXTENSION = ".otio"


class SequenceOps(OperationsBase):
    def _sequence_path(self, path: str | Path) -> Path:
        found = self.path(path)
        if found.suffix.lower() != EXTENSION:
            raise Invalid("A sequence is an .otio file, not {name}", name=found.name)
        return found

    def _read_sequence(self, found: Path) -> sequences.Sequence:
        try:
            text = files.read_text(found)[0]
        except FileNotFoundError:
            raise NotFound("There's no sequence {path}", path=str(found)) from None
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        try:
            return sequences.read(text, found.parent)
        except media.Invalid as e:
            raise Invalid("{name}: {error}", name=found.name, error=str(e)) from e

    def _write_sequence(self, found: Path, seq: sequences.Sequence) -> None:
        try:
            files.write_text(found, sequences.written(seq, found.parent))
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    def _sequence_described(self, found: Path, seq: sequences.Sequence) -> dict[str, Any]:
        out = {"path": str(found), **sequences.described(seq, self.paths.files)}
        # Whether each marker's run is one this JIG set (`marker_runs.py`).
        allowed = {m.id: self._marker_allowed(found, seq, m) for m in seq.markers if m.run}
        for m in out["markers"]:
            if m["id"] in allowed:
                m["allowed"] = allowed[m["id"]]
        return out

    async def _sequence_edit(
        self,
        path: str | Path,
        change: Callable[[sequences.Sequence], str],
        cause: Cause | None,
    ) -> dict[str, Any]:
        """Read a sequence, change it, write it, one edit at a time per file. `change` says
        what it did, for the log."""
        found = self._sequence_path(path)
        self._keep_out(cause, found)
        locks: dict[Path, asyncio.Lock] = self.__dict__.setdefault("_sequence_locks", {})
        async with locks.setdefault(found, asyncio.Lock()):
            seq = await asyncio.to_thread(self._read_sequence, found)
            # A run's signature covers its marker's name and frame and the frame rate
            # (`marker_runs.py`): what the user changes keeps those allowed, a node's doesn't.
            was = {m.id for m in seq.markers if self._marker_allowed(found, seq, m)}
            try:
                said = change(seq)
            except media.Invalid as e:
                raise Invalid(str(e)) from e
            if not by_run_or_agent(cause):
                for m in seq.markers:
                    if m.id in was and m.run:
                        m.allowed = self._sign_marker_run(found, seq, m)
            await asyncio.to_thread(self._write_sequence, found, seq)
        self._files_changed(f"{said} in {found}", cause, found)
        return self._sequence_described(found, seq)

    def new_sequence(
        self,
        folder: str = "",
        name: str = "sequence.otio",
        *,
        title: str = "",
        frame_rate: float = 24.0,
        width: int = 0,
        height: int = 0,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """An empty sequence, an `.otio` file in `folder` (its extension added when it hasn't
        it), at a frame rate and size (0 takes the first video's or picture's)."""
        if not name.lower().endswith(EXTENSION):
            name = (name.strip() or "sequence") + EXTENSION
        try:
            target = files.join(self.paths.files, folder, name)
        except ValueError as e:
            raise Invalid(str(e)) from e
        seq = sequences.Sequence(
            name=title.strip() or Path(name).stem, frame_rate=frame_rate, width=width, height=height
        )
        try:
            sequences.check(seq)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        if if_exists not in ("overwrite", "number", "error"):
            raise Invalid(
                "If Exists is overwrite, number or error, not {value}", value=repr(if_exists)
            )
        written = self.write_file(
            target,
            sequences.written(seq, target.parent),
            cause=cause,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
        )
        return self._sequence_described(written, seq)

    def sequence_info(self, path: str | Path) -> dict[str, Any]:
        """What a sequence holds: its frame rate, size and range, and its strips, cross-dissolves
        and markers with their ids."""
        found = self._sequence_path(path)
        return self._sequence_described(found, self._read_sequence(found))

    async def change_sequence(
        self, path: str | Path, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        def change(seq: sequences.Sequence) -> str:
            sequences.change_sequence(seq, changes)
            return f"Changed {', '.join(changes) or 'nothing'}"

        return await self._sequence_edit(path, change, cause)

    async def add_strip(
        self,
        path: str | Path,
        kind: str = "file",
        source: str = "",
        *,
        colour: str = "#808080",
        sound: bool = True,
        channel: int = 1,
        frame: int = 0,
        length: int = 0,
        offset: int = 0,
        name: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Add a strip: `kind` file (a picture's image strip, a video's movie strip with its
        sound in the audio channel of the same number, unless `sound` is off, or a sound file's
        or a MIDI file's sound strip, its notes' beats at the sequence's Tempo), sound (only a
        file's sound) or colour. At `frame` (-1 after the last strip),
        in `channel` or the lowest above it with room. Gives the sequence and the strips'
        ids."""
        if kind not in ("file", "sound", "colour"):
            raise Invalid("Kind is file, sound or colour, not {kind}", kind=repr(kind))
        found = self._sequence_path(path)
        kinds, file, seconds, rate, beats = ["colour"], None, 0.0, 0.0, 0.0
        if kind != "colour":
            try:
                file = media.source(self.paths.files, source)
            except media.Invalid as e:
                raise Invalid(str(e)) from e
            self._keep_out(cause, file, reading=True)
            if music.is_midi(file):
                # A MIDI file's notes play at the sequence's Tempo, its length in beats.
                kinds, beats = ["sound"], self.load_midi(file, 1, cause)["beats"]
                if not beats:
                    raise Invalid("{name} has no notes", name=file.name)
            else:
                kinds, seconds, rate = await self._strip_kinds(file, kind, sound)
        added: list[str] = []

        def change(seq: sequences.Sequence) -> str:
            nonlocal seconds
            if beats:
                seconds = beats * 60 / seq.tempo
            if not seq.strips and "movie" in kinds and rate:
                # The first movie's frame rate, as Blender's Use Movie Framerate.
                seq.frame_rate = round(rate, 3)
            made = sequences.add_strips(
                seq,
                kinds,
                channel=channel,
                start=frame,
                length=length,
                offset=offset,
                source=str(file) if file else None,
                colour=colour,
                name=name.strip() or (file.name if file else "Colour"),
                media_length=int(seconds * seq.frame_rate + 1e-6),
            )
            added.extend(s.id for s in made)
            return f"Added {' and '.join(s.kind for s in made)} strip {made[0].name}"

        out = await self._sequence_edit(found, change, cause)
        return {**out, "added": added}

    async def _strip_kinds(
        self, file: Path, kind: str, sound: bool
    ) -> tuple[list[str], float, float]:
        """What strips a file makes, how long it is in seconds, and its video's frame rate."""
        if file.suffix.lower().lstrip(".") in PICTURES and kind == "file":
            return ["image"], 0.0, 0.0
        try:
            info = await media.probe(file, self._program_env())
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        seconds = float(info.get("duration") or 0)
        if kind == "sound" or not info.get("video_codec"):
            if not info.get("audio_codec"):
                raise Invalid("{name} has no sound", name=file.name)
            return ["sound"], seconds, 0.0
        made = ["movie", "sound"] if sound and info.get("audio_codec") else ["movie"]
        return made, seconds, float(info.get("frame_rate") or 0)

    async def change_strips(
        self,
        path: str | Path,
        strips: Any,
        *,
        move: int = 0,
        channels: int = 0,
        changes: dict[str, Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Move strips and change their fields (`sequences.change_strips`)."""
        given = self._sequence_ids(strips)

        def change(seq: sequences.Sequence) -> str:
            done = sequences.change_strips(
                seq, given, move=move, channels=channels, changes=dict(changes or {})
            )
            return f"Changed {len(done)} strip{'s' if len(done) != 1 else ''}"

        return await self._sequence_edit(path, change, cause)

    async def remove_strips(
        self, path: str | Path, strips: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        given = self._sequence_ids(strips)
        removed: list[str] = []

        def change(seq: sequences.Sequence) -> str:
            removed.extend(s.id for s in sequences.remove_strips(seq, given))
            return f"Removed {len(removed)} strip{'s' if len(removed) != 1 else ''}"

        return {**await self._sequence_edit(path, change, cause), "removed": removed}

    async def split_strips(
        self, path: str | Path, strips: Any, frame: int, cause: Cause | None = None
    ) -> dict[str, Any]:
        given = self._sequence_ids(strips)
        added: list[str] = []

        def change(seq: sequences.Sequence) -> str:
            added.extend(s.id for s in sequences.split_strips(seq, given, frame))
            return f"Split {len(added)} strip{'s' if len(added) != 1 else ''} at frame {frame}"

        return {**await self._sequence_edit(path, change, cause), "added": added}

    async def add_transition(
        self, path: str | Path, strips: Any, length: int = 24, cause: Cause | None = None
    ) -> dict[str, Any]:
        given = self._sequence_ids(strips)
        made: list[str] = []

        def change(seq: sequences.Sequence) -> str:
            made.append(sequences.add_transition(seq, given, length).id)
            return f"Added a cross-dissolve of {length} frames"

        return {**await self._sequence_edit(path, change, cause), "transition": made[0]}

    async def change_transitions(
        self,
        path: str | Path,
        transitions: Any,
        changes: dict[str, Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Change cross-dissolves' Length, Before and After (`sequences.change_transitions`)."""
        given = self._sequence_ids(transitions)

        def change(seq: sequences.Sequence) -> str:
            sequences.change_transitions(seq, given, dict(changes or {}))
            return f"Changed {len(given)} cross-dissolve{'s' if len(given) != 1 else ''}"

        return await self._sequence_edit(path, change, cause)

    async def remove_transitions(
        self, path: str | Path, transitions: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        given = self._sequence_ids(transitions)

        def change(seq: sequences.Sequence) -> str:
            n = sequences.remove_transitions(seq, given)
            return f"Removed {n} cross-dissolve{'s' if n != 1 else ''}"

        return await self._sequence_edit(path, change, cause)

    async def add_marker(
        self,
        path: str | Path,
        name: str = "",
        frame: int = 0,
        colour: str = "red",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        made: list[str] = []

        def change(seq: sequences.Sequence) -> str:
            m = sequences.add_marker(seq, name, frame, colour)
            made.append(m.id)
            return f"Added marker {m.name}"

        return {**await self._sequence_edit(path, change, cause), "marker": made[0]}

    async def change_markers(
        self,
        path: str | Path,
        markers: Any,
        *,
        move: int = 0,
        changes: dict[str, Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        given = self._sequence_ids(markers)
        found = self._sequence_path(path)

        def change(seq: sequences.Sequence) -> str:
            sequences.change_markers(seq, given, move, dict(changes or {}))
            if "run" in (changes or {}):
                # Set by the user, so this JIG allows it; a node's waits for Allow
                # (`marker_runs.py`).
                mine = not by_run_or_agent(cause)
                for m in seq.markers:
                    if m.id in given:
                        m.allowed = self._sign_marker_run(found, seq, m) if mine else ""
            return f"Changed {len(given)} marker{'s' if len(given) != 1 else ''}"

        return await self._sequence_edit(path, change, cause)

    async def remove_markers(
        self, path: str | Path, markers: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        given = self._sequence_ids(markers)

        def change(seq: sequences.Sequence) -> str:
            n = sequences.remove_markers(seq, given)
            return f"Removed {n} marker{'s' if n != 1 else ''}"

        return await self._sequence_edit(path, change, cause)

    @staticmethod
    def _sequence_ids(value: Any) -> list[str]:
        try:
            return sequences.ids(value)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
