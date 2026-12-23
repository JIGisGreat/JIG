"""Files attached to a chat's message (docs/editors/chat/composer.md#files): documents, spreadsheets
or any other file, kept with the message as paths and given to the agent as a list after what was
said, for its tools to read. A file the editor uploads is written into the files folder first
(`PUT /api/files/raw`), so an attachment is always a file JIG has."""

from __future__ import annotations

from typing import Any

from .base import Cause, Invalid, OperationsBase


def with_files(text: str, attached: list[str] | None) -> str:
    """What the agent reads of a message: its text, then the files attached to it."""
    if not attached:
        return text
    listed = "\n".join(f"- {p}" for p in attached)
    return f"{text}\n\n[Attached files, for your tools to read]\n{listed}".strip()


class AttachmentOps(OperationsBase):
    def attached_files(self, value: Any, cause: Cause | None = None) -> list[str]:
        """Files to attach, a list of paths or text with one per line, each checked to be a file
        and, for a run or an agent, one a tool could read (`_keep_out`): one in the files folder
        as a path from it, as tools take it, others whole."""
        given = value.splitlines() if isinstance(value, str) else value or []
        if not isinstance(given, list):
            raise Invalid("Files is a list of paths")
        out: list[str] = []
        for p in (str(g).strip() for g in given):
            if not p:
                continue
            target = self.path(p)
            self._keep_out(cause, target, reading=True)
            if not target.is_file():
                raise Invalid("there's no file {path} to attach", path=repr(p))
            try:
                shown = target.relative_to(self.paths.files).as_posix()
            except ValueError:
                shown = str(target)
            if shown not in out:
                out.append(shown)
        return out
