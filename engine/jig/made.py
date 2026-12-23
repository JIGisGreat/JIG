"""What a zone's pass made in the cache, let go as the zone moves on when nothing names it
(docs/graph/zones/how-zones-run.md#what-a-pass-makes): a Repeat zone building a geometry pass by
pass writes a file a pass, which would otherwise wait an hour for the sweep
(`references.Kept.sweep`).

A file is a pass's when the pass wrote it and nothing had it before. It stops being the pass's,
and is left to the sweep, as soon as anything outside the pass and the zones it's in writes the
same content or reads it (`seen`): a branch beside the zone, or a pass beside it at once, may be
holding it. What the pass gives on keeps its files, which become its zone's; a file the zone's
results name is the pass's around the zone, or nobody's at the outermost. A pass or zone handed on
is closed: a thread still working for a stopped pass writes files nobody holds, left to the sweep.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Iterable, Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import Any

# The pass whose body is running here, set for its tasks and threads as they're made.
_making: ContextVar[Made | None] = ContextVar("made", default=None)
# Each file a pass made and still holds alone, and which pass (or zone) it's held by.
_owners: dict[Path, Made] = {}
# A reference's id in any text: `<kind>:<16 hex>`, as `references.REFERENCE`.
_ID = re.compile(r"(?:image|media|tensor|geometry|material):([0-9a-f]{16})(?![0-9a-f])")


class Made:
    """The files one pass, or one zone's passes, made and hold alone."""

    def __init__(self, parent: Made | None = None) -> None:
        self.parent = parent
        self.paths: set[Path] = set()
        self.closed = False  # handed on: what's written for it now is nobody's

    @contextlib.contextmanager
    def making(self) -> Iterator[Made]:
        """What's written in this block, its tasks and threads too, is this one's."""
        token = _making.set(self)
        try:
            yield self
        finally:
            _making.reset(token)

    def let_go(self, keep: set[str]) -> int:
        """Delete the files held whose ids `keep` hasn't; returns how many went."""
        gone = 0
        for path in list(self.paths):
            if _owners.get(path) is not self:
                self.paths.discard(path)
            elif path.name[:16] not in keep:
                self.paths.discard(path)
                del _owners[path]
                with contextlib.suppress(OSError):
                    path.unlink()
                    gone += 1
        return gone

    def hand_to(self, other: Made | None) -> None:
        """The files still held become `other`'s, or nobody's (the sweep's) without one or with
        a closed one. This one is closed: what's written for it from now on is nobody's."""
        self.closed = True
        if other is not None and other.is_closed():
            other = None
        for path in self.paths:
            if _owners.get(path) is self:
                if other is None:
                    del _owners[path]
                else:
                    _owners[path] = other
                    other.paths.add(path)
        self.paths = set()

    def is_closed(self) -> bool:
        """Whether this, or a pass or zone it runs inside, was handed on."""
        at: Made | None = self
        while at is not None:
            if at.closed:
                return True
            at = at.parent
        return False

    def within(self, other: Made) -> bool:
        """Whether this is `other` or runs inside it."""
        at: Made | None = self
        while at is not None:
            if at is other:
                return True
            at = at.parent
        return False


def current() -> Made | None:
    """The pass whose body is running here, if any."""
    return _making.get()


def wrote(path: Path) -> None:
    """A new file was written: the running pass's, unless another pass just claimed it."""
    made = _making.get()
    if made is None or made.is_closed():  # a stopped pass's thread still writing: the sweep's
        return
    owner = _owners.get(path)
    if owner is not None and not made.within(owner):
        del _owners[path]  # two passes at once made the same: neither lets it go
        return
    _owners[path] = made
    made.paths.add(path)


def seen(path: Path) -> None:
    """A file was written again or read: if not by the pass holding it, it's no longer held."""
    owner = _owners.get(path)
    if owner is None:
        return
    made = _making.get()
    if made is None or not made.within(owner):
        del _owners[path]


def ids_in(values: Iterable[Any]) -> set[str]:
    """The ids of the references in values as JSON would write them."""
    found: set[str] = set()
    for value in values:
        text = value if isinstance(value, str) else json.dumps(value, default=str)
        if ":" in text:
            found.update(_ID.findall(text))
    return found
