"""Markers that run workflows (docs/editors/timeline.md#markers-that-run-workflows): a marker
names a workflow asset and its inputs, and playback passing it starts that run, as a widget's
control event does. A sequence is a file that can come from anywhere, so a marker's run is
allowed only when this engine set it: JIG signs what it runs with a key of its own
(`Paths.marker_key`), kept in the file with it, and one it didn't sign, or one changed since,
doesn't run until it's set again (the Timeline's Allow). Only a run the user sets is signed: one
a node sets (Change Markers in a run, or an agent's call) waits for Allow too, so nothing sets up
a run that starts on playback without the user seeing it.

The signature covers what the run is given: the marker's id, its name and frame, the sequence's
frame rate and its path, as well as the run. So a marker renamed or moved by a node, or copied
into another file, waits for Allow; one the user changes is signed again if it was allowed."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

from .. import bindings as bindings_
from .. import sequences
from ..runs import INTERACTIVE
from .base import Invalid, NotFound, OperationsBase, user


class MarkerRunOps(OperationsBase):
    def _marker_key(self) -> bytes:
        """This engine's key, made the first time it's needed, readable only by the user."""
        file: Path = self.paths.marker_key
        try:
            key = file.read_bytes()
            if len(key) >= 32:
                return key
        except FileNotFoundError:
            pass
        key = secrets.token_bytes(32)
        file.parent.mkdir(parents=True, exist_ok=True)
        # Made readable only by the user before a byte is written, then moved into place.
        part = file.with_name(f".{file.name}.{secrets.token_hex(4)}")
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(key)
            os.replace(part, file)
        finally:
            part.unlink(missing_ok=True)
        return key

    def _sign_marker_run(self, found: Path, seq: sequences.Sequence, m: sequences.Marker) -> str:
        """The signature a marker's run is kept with, for that marker in that file as it is
        now, with the event's fields it's given: none for no run."""
        if not m.run:
            return ""
        signed = {
            "marker": m.id,
            "name": m.name,
            "frame": m.frame,
            "rate": seq.frame_rate,
            "sequence": os.path.normpath(found),  # as `a/../seq.otio` is the file `seq.otio`
            "run": m.run,
        }
        text = json.dumps(signed, sort_keys=True, separators=(",", ":"))
        return hmac.new(self._marker_key(), text.encode(), hashlib.sha256).hexdigest()

    def _marker_allowed(self, found: Path, seq: sequences.Sequence, m: sequences.Marker) -> bool:
        """Whether a marker's run is one this engine set on it, as it is now."""
        return bool(m.run and m.allowed) and hmac.compare_digest(
            m.allowed, self._sign_marker_run(found, seq, m)
        )

    def run_marker(self, path: str | Path, marker: str) -> str:
        """Start what a marker runs, as playback passes it: its workflow with its inputs, each a
        value or a field of the event (`name`, `frame` from 0, `time` in seconds, `sequence`,
        its path, and `marker`, its id). An interactive run, the user's as they play it, in the
        window's project. Refused when the marker runs nothing, or JIG didn't set what it runs.
        Returns the run's id."""
        found = self._sequence_path(path)
        seq = self._read_sequence(found)
        m = next((x for x in seq.markers if x.id == marker), None)
        if m is None:
            raise NotFound(
                "The sequence has no marker {id}: Sequence Info lists them", id=repr(marker)
            )
        if not m.run:
            raise Invalid("Marker {name} runs nothing", name=m.name)
        if not self._marker_allowed(found, seq, m):
            raise Invalid(
                "Marker {name}'s run wasn't set in this JIG: allow it in the Timeline first",
                name=m.name,
            )
        event = {
            "name": m.name,
            "frame": m.frame,
            "time": round(m.frame / seq.frame_rate, 3),
            "sequence": str(found),
            "marker": m.id,
        }
        inputs = {
            k: bindings_.Binding.model_validate(v) for k, v in (m.run.get("inputs") or {}).items()
        }
        source = {
            "kind": "sequence",
            "path": str(found),
            "name": seq.name or found.stem,
            "marker": m.id,
            "title": m.name,
        }
        run, error = self.start_target(
            str(m.run.get("workflow") or ""), inputs, event, source, INTERACTIVE, place=user()
        )
        if run is None:
            raise Invalid("Marker {name} can't run: {error}", name=m.name, error=error)
        return run.id
