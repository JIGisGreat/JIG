"""JIG's own files, kept from runs, agents, API tokens and the print page's pass
(docs/architecture/sign-in/account.md#operations).

- **Always refused:** the config folder (settings, the account, sessions and tokens), the logs and
  the key file.
- **The data and cache folders** too, whole, but for the files folder when it's kept inside one:
  JIG's documents there (agents, projects, workflows, imports, skills, the database's password…)
  hold what only the user may change, such as tool approval, a workflow's lock or a package's
  signer. A whole folder, not a list of its stores, so a store added later is kept out too.
- **Read, not changed:** what JIG keeps there as the values runs pass on (`results`): a picture a
  run made, a synth's or a voice's sound, a Media recipe, a geometry, a material, an image
  resource. Images to Video, Save Media and the like read them by path.
- **Read, not changed:** the files folder's own trash (`.jig-trash`), which only the trash's
  operations change.

JIG's own writes there don't come through here: they're the engine's, with no cause.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .. import files
from ..account import key_file
from ..context import HELD
from ..paths import Paths
from .errors import Invalid


def held(cause: dict[str, Any] | None) -> bool:
    """Whether what asked is kept out of JIG's own files: a run or an agent, or the user's request
    with an API token or the print page's pass (`HELD`, which the gate sets)."""
    if cause is not None and cause.get("kind") != "user":
        return True
    return HELD.get() is not None


def results(paths: Paths) -> list[Path]:
    """Where JIG keeps the values runs pass on as files, which they may read."""
    cache = paths.cache
    kept = [paths.images, paths.media, paths.synth, paths.tensors, paths.geometry]
    kept += [paths.materials, cache / "spoken", cache / "music", cache / "mcp-audio"]
    return [*kept, paths.image_resources]


def refuse(
    paths: Paths,
    inherited: dict[str, str],
    targets: tuple[Path | None, ...],
    holding: bool,
    reading: bool,
) -> None:
    """Refuse the first of `targets` that's one of JIG's own files. `holding`: a folder holding
    them counts too, for an operation that takes a folder whole. `reading`: it's only read, so
    `results` may be."""
    own = [(paths.config, "JIG's settings and account"), (paths.logs, "JIG's logs")]
    if key := key_file.named(inherited):
        own.append((Path(key).expanduser(), "the key file"))
    stores = [(paths.data, "JIG's data"), (paths.cache, "JIG's cache")]
    readable = results(paths) if reading else []
    for p in targets:
        if p is None:
            continue
        # The files folder's own trash is changed only by the trash's operations: a record
        # written there would say where Restore puts things.
        if not reading and files.overlaps(p, paths.files_trash):
            raise _refused(p, "JIG's trash", paths.files_trash)
        for folder, what in own:
            if files.overlaps(p, folder, holding):
                raise _refused(p, what, folder)
        for folder, what in stores:
            if not files.overlaps(p, folder, holding):
                continue
            # The files folder, kept inside it, is the user's as anywhere else: where the path
            # really is, so a link in the files folder to JIG's own files is theirs.
            if _really_in(p, paths.files) and files.overlaps(paths.files, folder):
                continue
            if any(_really_in(p, r) for r in readable):
                continue
            raise _refused(p, what, folder)


def _really_in(p: Path, folder: Path) -> bool:
    """Whether `p`, its links followed, is `folder` or inside it, its links followed too."""
    return Path(os.path.realpath(p)).is_relative_to(os.path.realpath(folder))


def _refused(p: Path, what: str, folder: Path) -> Invalid:
    return Invalid(
        "{abspath}: runs, agents and API tokens don't reach {what} ({folder}), only the user does",
        abspath=os.path.abspath(p),
        what=what,
        folder=folder,
    )
