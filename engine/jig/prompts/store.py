"""The `PromptStore`: prompts, a Markdown file each in `data/prompts/`."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..storage import ID_PATTERN, ReadCache, write_atomic
from .files import PROMPT_PREFIX, Prompt, read_prompt, text, with_id


class PromptStore:
    """Prompts, a Markdown file each in `data/prompts/`, named by id. What's read from each file
    is kept until the file changes, so the `Prompt`s given out are shared: never change one."""

    def __init__(self, folder: Path):
        self.folder = folder
        self._files: ReadCache[Prompt | None] = ReadCache()
        # Told of each file it's about to change, so the watcher knows the change for JIG's own.
        self.wrote: Callable[[Path], object] = lambda _path: None

    def _find(self, pid: str) -> tuple[Path, Prompt | None]:
        """The prompt with this id and its file: the file named by it, unless its front matter
        says otherwise, else one whose front matter has it (renamed by hand). For one that
        doesn't exist, the file it would be."""
        pid = pid.strip().removeprefix(PROMPT_PREFIX)
        if not ID_PATTERN.fullmatch(pid):
            raise ValueError(f"invalid prompt id {pid!r}")
        named = self.folder / f"{pid}.md"
        found = self._read(named)
        if found is not None and found.id == pid:
            return named, found
        moved = next((p for p in self.list() if p.id == pid), None)
        return (moved.path, moved) if moved else (named, None)

    def _path(self, pid: str) -> Path:
        return self._find(pid)[0]

    def list(self) -> list[Prompt]:
        """Every prompt, each id once: a file named by its id comes before one that claims it."""
        if not self.folder.is_dir():
            return []
        out: dict[str, Prompt] = {}
        files = sorted(self.folder.glob("*.md"), key=lambda f: f.name)
        self._files.keep(files)
        for f in files:
            p = self._read(f)
            if p is not None and (p.id not in out or f.stem == p.id):
                out[p.id] = p
        return sorted(out.values(), key=lambda p: p.path.name)

    def _read(self, path: Path) -> Prompt | None:
        if not ID_PATTERN.fullmatch(path.stem):
            return None
        return self._files.get(path, read_prompt)

    def get(self, pid: str) -> Prompt | None:
        try:
            return self._find(pid)[1]
        except ValueError:
            return None

    def create(self, pid: str, meta: dict[str, Any], template: str) -> Prompt:
        """A new prompt under a new id (made here, so no file can claim it yet)."""
        if not ID_PATTERN.fullmatch(pid):
            raise ValueError(f"invalid prompt id {pid!r}")
        path = self.folder / f"{pid}.md"
        if path.exists():
            raise ValueError(f"there's a prompt {pid!r} already")
        self.folder.mkdir(parents=True, exist_ok=True)
        meta = {"id": pid, **{k: v for k, v in meta.items() if k != "id"}}
        self.wrote(path)
        path.write_text(text(meta, template))
        self._files.forget(path)
        made = self._read(path)
        assert made is not None
        return made

    def update(self, pid: str, changes: dict[str, Any]) -> Prompt:
        """Change a prompt's front matter (None removes a field) and, with `template`, the rest
        of its file."""
        prompt = self.get(pid)
        if prompt is None:
            raise ValueError(f"no prompt {pid!r}")
        # The id goes first, and into a file that didn't have it.
        meta = {"id": prompt.id, **{k: v for k, v in prompt.meta.items() if k != "id"}}
        for k, v in changes.items():
            if k in ("template", "id"):
                continue
            if v is None:
                meta.pop(k, None)
            else:
                meta[k] = v
        template = str(changes["template"] or "") if "template" in changes else prompt.template
        self.wrote(prompt.path)
        prompt.path.write_text(text(meta, template))
        self._files.forget(prompt.path)
        done = self.get(prompt.id)
        assert done is not None
        return done

    def write(self, pid: str, raw: str) -> None:
        """Write a prompt's file as it is, with `pid` in its front matter (an import,
        docs/library/sharing/README.md)."""
        path = self._path(pid)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.wrote(path)
        write_atomic(path, with_id(raw, pid))
        self._files.forget(path)

    def delete(self, pid: str) -> bool:
        path = self._path(pid)
        self._files.forget(path)
        if not path.is_file():
            return False
        self.wrote(path)
        path.unlink()
        return True
