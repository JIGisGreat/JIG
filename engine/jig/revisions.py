"""A whole document's revision, for a write that must not replace a change it never saw
(docs/architecture/operations/how-it-works.md#whole-document-writes).

A revision is the SHA-256 of the file's bytes, `""` for a file that isn't there. A reader (the
window, an editor) is given the one it read; a write that sends it back as `expect` is refused
(`Changed`) if the file has been written since: by another tab, an agent, a node or an undo.
A write that sends none (a node, an agent) replaces what's there, as before. Check and write
happen under `held`, so two writers can't both pass the check."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

held = threading.RLock()


def of_file(path: Path) -> str:
    """The revision of the document at `path`: its bytes' SHA-256, or `""` if it isn't there."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def check(expect: str | None, path: Path, name: str) -> None:
    """Refuse (`Changed`) when `expect` is given and isn't the document's revision now."""
    if expect is not None and of_file(path) != expect.lower():
        from .operations.errors import Changed  # not at the top: the stores import this module

        raise Changed("“{name}” has been changed since, so it was left as it is", path, name=name)


class OwnWrites:
    """The revisions one writer (an editor tab, by its client id) left, each with the one it
    replaced, for a document the same tab may write again before its last write has answered:
    the layout's save made as the page closes, which can't wait for the one in flight. A write
    expecting a revision this tab's own later writes replaced still finds the document as this
    tab left it. Kept for the last few writes only; call under `held`."""

    KEEP = 64

    def __init__(self) -> None:
        self._replaced: dict[str, tuple[str, str]] = {}

    def wrote(self, client: str | None, before: str, after: str) -> None:
        if client is None or before == after:
            return
        self._replaced.pop(after, None)
        self._replaced[after] = (client, before)
        while len(self._replaced) > self.KEEP:
            self._replaced.pop(next(iter(self._replaced)))

    def follows(self, now: str, expect: str, client: str | None) -> bool:
        """Whether `now` is `expect`, or only `client`'s own writes have come after it."""
        seen: set[str] = set()
        while now != expect:
            step = self._replaced.get(now)
            if client is None or step is None or step[0] != client or now in seen:
                return False
            seen.add(now)
            now = step[1]
        return True
