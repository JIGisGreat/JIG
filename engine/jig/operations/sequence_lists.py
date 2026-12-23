"""Edit decision lists (docs/nodes/sequences.md#edit-decision-lists): a sequence exported for
another editor, as OpenTimelineIO or CMX 3600, saying what the list left out; and Load
Sequence, which makes a sequence Media, reading a list from another editor too, its files found
by name or reel (`sequences/lists.py`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import files, media, music, sequences
from .base import Cause, Invalid, NotFound, OperationsBase, _os_message


class SequenceListOps(OperationsBase):
    def export_sequence(
        self,
        path: str | Path,
        fmt: str = "otio",
        folder: str = "",
        name: str = "",
        *,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Write a sequence as an edit decision list: `fmt` otio or cmx_3600, in `folder` (the
        sequence's own when empty), named `name` (the sequence's with the list's extension when
        empty; the extension added when it hasn't it). Gives the list's path and what it left
        out, as English and as messages."""
        found = self._sequence_path(path)
        if fmt not in sequences.FORMATS:
            raise Invalid("Format is otio or cmx_3600, not {format}", format=repr(fmt))
        extension = sequences.EXTENSIONS[fmt]
        name = name.strip() or found.stem + extension
        if not name.lower().endswith(extension):
            name += extension
        try:
            target = files.join(self._folder(folder) or found.parent, "", name)
        except ValueError as e:
            raise Invalid(str(e)) from e
        self._keep_out(cause, found, target)
        seq = self._read_sequence(found)
        try:
            text, left = sequences.exported(seq, target.parent, fmt)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        written = self.write_file(
            target, text, cause=cause, if_exists=if_exists, padding=padding, delimiter=delimiter
        )
        return {
            "path": str(written),
            "left_out": [str(m) for m in left],
            "left_out_said": [m.said() for m in left],
        }

    def load_sequence(
        self, path: str | Path, frame_rate: float = 24.0, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A sequence as Media, a recipe whose source is what's drawn and heard of it: JIG's
        `.otio`, another editor's, or a CMX 3600 `.edl` at `frame_rate`, which it doesn't say.
        A file it names that isn't there is looked for beside it and among the files. For a run
        or an agent, neither it nor a file it names is one of JIG's own (`_keep_out`)."""
        found = self.path(path)
        self._keep_out(cause, found, reading=True)
        suffix = found.suffix.lower()
        if suffix not in sequences.LISTS:
            raise Invalid("A sequence is an .otio or .edl file, not {name}", name=found.name)
        if not 0 < frame_rate <= 1000:
            raise Invalid("Frame Rate is more than 0 and at most 1000")
        try:
            text = files.read_text(found)[0]
        except FileNotFoundError:
            raise NotFound("There's no sequence {path}", path=str(found)) from None
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        try:
            seq = sequences.read_list(text, suffix, found.parent, frame_rate)
            sequences.find_reels(seq, [found.parent, self.paths.files])
            sources = (self.path(s.source) for s in seq.strips if s.source)
            self._keep_out(cause, *sources, reading=True)
            played = {
                s.source: str(self.render_midi(s.source, seq.tempo, cause))
                for s in seq.strips
                if s.source and not s.mute and music.is_midi(s.source)
            }
            return media.recipe(sequences.as_media(seq, played, found.name), self.paths.files)
        except media.Invalid as e:
            raise Invalid("{name}: {error}", name=found.name, error=str(e)) from e
