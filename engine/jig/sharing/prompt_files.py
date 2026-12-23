"""A prompt's Markdown file in a package, or imported on its own: its front matter checked, as
the library reads it (`prompts.front_problem`), before anything is written."""

from __future__ import annotations

import hashlib
from typing import Any

from .. import prompts
from .kinds import PROMPT, PackageError

# The most front matter a prompt file has, in KB.
KB = prompts.files.MAX_FRONT // 2**10


def refuse_front(text: str, prompt: str = "") -> None:
    """A PackageError for a prompt whose front matter the library wouldn't read; `prompt` names
    it among a package's."""
    problem = prompts.front_problem(text)
    if problem == "long" and prompt:
        raise PackageError(
            "prompt {prompt}'s front matter is longer than {most} KB", prompt=prompt, most=KB
        )
    if problem == "long":
        raise PackageError("its front matter is longer than {most} KB", most=KB)
    if problem and prompt:
        raise PackageError("prompt {prompt}'s front matter uses YAML aliases", prompt=prompt)
    if problem:
        raise PackageError("its front matter uses YAML aliases")


def prompt_file(text: str, name: str = "") -> dict[str, Any]:
    """A prompt's Markdown file as a document to import: under the id in its front matter, else
    one taken from its content, so importing it twice finds the first copy. `name` (the file's)
    names one whose front matter doesn't."""
    refuse_front(text)
    meta, body = prompts.parse(text)
    pid = prompts.own_id(meta) or hashlib.sha256(text.encode()).hexdigest()[:32]
    if not meta.get("name") and name:
        text = prompts.text({**meta, "name": name}, body)
    return {"format": PROMPT, "id": pid, "text": text}
