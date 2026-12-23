"""What a path or a file's name is refused for, in JIG's words rather than Python's or the
system's: something there already, a name too long, a NUL in a path."""

from __future__ import annotations

import os
from pathlib import Path

from ..messages import Said, Wrong


class Taken(Said, FileExistsError):
    """Something is already at `path` and Overwrite is off, so the caller can ask to replace it."""

    def __init__(self, path: Path):
        super().__init__("{path} exists and Overwrite is off", path=path)
        self.path = path


# The longest name a file can have, in bytes, on the systems JIG runs on (Linux's, macOS's and
# Windows's NAME_MAX, more or less).
NAME_MAX = 255


class TooLong(Said, OSError):
    """A file's name is longer than a folder can hold, said of the name asked for (a write's
    temporary file's would name that one instead)."""

    def __init__(self, path: Path):
        super().__init__(
            "“{name}” is too long for a file's name: at most {most} bytes",
            name=path.name,
            most=NAME_MAX,
        )
        self.path = path


def no_nul(path: str | os.PathLike[str]) -> None:
    """Refuse a path with a NUL character in it, which no system's paths hold, in JIG's words
    rather than Python's ("embedded null byte")."""
    if "\0" in os.fspath(path):
        raise Wrong("A path can't hold a NUL character")
