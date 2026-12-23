"""Skills: folders in `data/skills/` with a `SKILL.md`, in the Agent Skills layout
(docs/ai/skills/README.md)."""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..storage import ID_PATTERN, ReadCache

SKILL_PREFIX = "skill:"


# ── Skills ────────────────────────────────────────────────────────────────────

_FRONT = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)


# A skill's licence is Agent Skills' own `license` field (agentskills.io), spelled as they spell it.
SKILL_LICENCE = "license"


def parse_skill(text: str) -> tuple[dict[str, Any], str]:
    """A SKILL.md's front matter (simple `key: value` lines, and `- item` lists under a key) and
    its instructions."""
    m = _FRONT.match(text)
    if not m:
        return {}, text
    meta: dict[str, Any] = {}
    key = None
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and key:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(_scalar(line.lstrip()[2:]))
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        key = k.strip()
        meta[key] = _scalar(v) if v.strip() else []
    return meta, m.group(2)


def _scalar(v: str) -> Any:
    v = v.strip()
    # Quoted as `front_matter` quotes (JSON's escapes, which YAML's double quotes share), so a
    # value read and written again stays the same; or in YAML's single quotes.
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    # A tool entry other than a plain workflow or node, as JSON: YAML reads it as a mapping too.
    if v.startswith("{") and v.endswith("}"):
        try:
            return json.loads(v)
        except ValueError:
            return v
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    return v


@dataclass
class Skill:
    id: str
    name: str
    description: str
    instructions: str
    # The tools loading it lends the agent, as a `tools` value's entries.
    tools: list[dict[str, Any]]
    meta: dict[str, Any]
    path: Path
    updated: float

    @property
    def key(self) -> str:
        return f"{SKILL_PREFIX}{self.id}"


def read_skill(md: Path) -> Skill | None:
    """A skill's SKILL.md, or None if it can't be read."""
    try:
        return skill_of(md.read_text(), md, md.stat().st_mtime) if md.is_file() else None
    except (OSError, ValueError):  # gone, or not text
        return None


def skill_of(text: str, md: Path, updated: float = 0.0) -> Skill:
    """A skill from its SKILL.md's text and where it's kept, as `prompts.prompt_of`."""
    meta, body = parse_skill(text)
    tools = meta.get("tools") or []
    own = meta.get("id")
    return Skill(
        id=own if isinstance(own, str) and ID_PATTERN.fullmatch(own) else md.parent.name,
        name=str(meta.get("name") or md.parent.name),
        description=str(meta.get("description") or ""),
        instructions=body.strip(),
        tools=tool_entries(tools if isinstance(tools, list) else [tools]),
        meta=meta,
        path=md,
        updated=updated,
    )


class SkillStore:
    """Skills, a folder each in `data/skills/`, named by id (docs/ai/skills/README.md), the id in
    the SKILL.md's front matter too; one copied in without it is known by its folder's name. What's
    read from a SKILL.md is kept until it changes, so the `Skill`s given out are shared: never
    change one. `wrote` is told of each folder it's about to change, so the watcher knows it."""

    def __init__(self, folder: Path):
        self.folder = folder
        self._files: ReadCache[Skill | None] = ReadCache()
        self.wrote: Callable[[Path], object] = lambda _path: None

    def _find(self, sid: str) -> tuple[Path, Skill | None]:
        """The skill with this id and its folder: the folder named by it, unless its front
        matter says otherwise, else one whose front matter has it (renamed by hand). For one
        that doesn't exist, the folder it would be."""
        sid = sid.strip().removeprefix(SKILL_PREFIX)
        if not ID_PATTERN.fullmatch(sid):
            raise ValueError(f"invalid skill id {sid!r}")
        named = self.folder / sid
        found = self._read(named)
        if found is not None and found.id == sid:
            return named, found
        moved = next((s for s in self.list() if s.id == sid), None)
        return (moved.path.parent, moved) if moved else (named, None)

    def _dir(self, sid: str) -> Path:
        return self._find(sid)[0]

    def list(self) -> list[Skill]:
        """Every skill, each id once: a folder named by its id comes before one that claims
        it."""
        if not self.folder.is_dir():
            return []
        out: dict[str, Skill] = {}
        dirs = sorted(self.folder.iterdir(), key=lambda d: d.name)
        self._files.keep(d / "SKILL.md" for d in dirs)
        for d in dirs:
            skill = self._read(d)
            if skill is not None and (skill.id not in out or d.name == skill.id):
                out[skill.id] = skill
        return sorted(out.values(), key=lambda s: s.path.parent.name)

    def _read(self, d: Path) -> Skill | None:
        return self._files.get(d / "SKILL.md", read_skill)

    def get(self, sid: str) -> Skill | None:
        try:
            return self._find(sid)[1]
        except ValueError:
            return None

    def create(
        self,
        sid: str,
        name: str,
        description: str,
        instructions: str,
        meta: dict[str, Any] | None = None,
    ) -> Skill:
        """A new skill under a new id (made here, so no folder can claim it yet), with any more
        front matter in `meta`."""
        if not ID_PATTERN.fullmatch(sid):
            raise ValueError(f"invalid skill id {sid!r}")
        d = self.folder / sid
        if d.exists():
            raise ValueError(f"there's a skill {sid!r} already")
        self.wrote(d)
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(skill_text(sid, name, description, instructions, meta))
        self._files.forget(d / "SKILL.md")
        skill = self._read(d)
        assert skill is not None
        return skill

    def update(self, sid: str, changes: dict[str, Any]) -> Skill:
        """Change a skill's front matter (name, description, catalogue, tags…; None removes a
        field) and, with `instructions`, the rest of its SKILL.md."""
        skill = self.get(sid)
        if skill is None:
            raise ValueError(f"no skill {sid!r}")
        # The id goes first, and into a SKILL.md that didn't have it.
        meta = {"id": skill.id, **{k: v for k, v in skill.meta.items() if k != "id"}}
        for k, v in changes.items():
            if k in ("instructions", "id"):
                continue
            if v is None:
                meta.pop(k, None)
            else:
                meta[k] = v
        if "instructions" in changes:
            body = f"{str(changes['instructions'] or '').strip()}\n"
        else:
            _, body = parse_skill(skill.path.read_text())
        self.wrote(skill.path)
        skill.path.write_text(skill_file(meta, body))
        self._files.forget(skill.path)
        updated = self.get(skill.id)
        assert updated is not None
        return updated

    def files(self, sid: str) -> list[str]:
        """Its other files (scripts, references, templates), as paths in its folder."""
        d = self._dir(sid)
        found = []
        stack = [d]
        while stack:
            here = stack.pop()
            try:
                entries = sorted(here.iterdir())
            except OSError:
                continue
            for f in entries:
                if f.name.startswith("."):
                    continue
                if f.is_dir():
                    stack.append(f)
                elif f != d / "SKILL.md":
                    found.append(str(f.relative_to(d)))
        return sorted(found)

    def read_files(self, sid: str) -> dict[str, bytes]:
        """Its other files' contents, by path in its folder."""
        return {rel: path.read_bytes() for rel, path in self.file_paths(sid).items()}

    def file_paths(self, sid: str) -> dict[str, Path]:
        """Its other files, by path in its folder (a package carries them)."""
        d = self._dir(sid)
        return {rel: d / rel for rel in self.files(sid)}

    def write(self, sid: str, text: str, files: Mapping[str, bytes]) -> None:
        """Write a skill as it is, its SKILL.md and other files, replacing one with its id (an
        import, docs/library/sharing/README.md). A package's files are copied a piece at a time
        (their mapping's `save`)."""
        d = self._home(sid)
        for rel in files:
            target = (d / rel).resolve()
            if not target.is_relative_to(d.resolve()) or target == (d / "SKILL.md").resolve():
                raise ValueError(f"a skill's file can't be at {rel!r}")
        self.wrote(d)
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(skill_with_id(text, sid))
        self._files.forget(d / "SKILL.md")
        save = getattr(files, "save", None)
        for rel in files:
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            if save is not None:
                save(rel, d / rel)
            else:
                (d / rel).write_bytes(files[rel])

    def _home(self, sid: str) -> Path:
        """The folder to write a skill into: its own, or, for a new one, the folder named by its
        id unless that holds something else (a skill whose SKILL.md names another id, or no
        skill), which is never replaced: then a free one beside it."""
        d, skill = self._find(sid)
        if skill is not None or not d.exists():
            return d
        n = 2
        while (free := self.folder / f"{sid[:58]}-{n}").exists():
            n += 1
        return free

    def delete(self, sid: str) -> bool:
        """Delete a skill's folder; False if there's no skill with this id (a folder named by
        it that holds another skill is left)."""
        d, skill = self._find(sid)
        self._files.forget(d / "SKILL.md")
        if skill is None or not d.is_dir():
            return False
        self.wrote(d)
        shutil.rmtree(d)
        return True


NODE_PREFIX = "node:"


def tool_entries(items: list[Any]) -> list[dict[str, Any]]:
    """A skill's `tools` as a `tools` value's entries: a link key is a workflow, `node:<type>` a
    node, any other entry written whole (docs/ai/skills/how-skills-work.md#skills-as-helpers)."""
    out = []
    for t in items:
        if isinstance(t, dict):
            out.append(t)
        elif isinstance(t, str) and t.startswith(NODE_PREFIX):
            out.append({"kind": "node", "ref": t.removeprefix(NODE_PREFIX)})
        elif isinstance(t, str) and t:
            out.append({"kind": "workflow", "ref": t})
    return out


def tool_items(entries: list[dict[str, Any]]) -> list[Any]:
    """Tool entries as a SKILL.md lists them: a plain workflow as its link key, a plain node as
    `node:<type>`, and one with settings (approval, set inputs…) whole."""
    out: list[Any] = []
    for e in entries:
        if set(e) == {"kind", "ref"} and e["kind"] == "workflow":
            out.append(e["ref"])
        elif set(e) == {"kind", "ref"} and e["kind"] == "node":
            out.append(f"{NODE_PREFIX}{e['ref']}")
        else:
            out.append(e)
    return out


def skill_text(
    sid: str, name: str, description: str, instructions: str, meta: dict[str, Any] | None = None
) -> str:
    front = {"id": sid, "name": name, "description": description, **(meta or {})}
    return f"{front_matter(front)}\n{instructions.strip()}\n"


def skill_with_id(text: str, sid: str) -> str:
    """A SKILL.md's text with `sid` as the id in its front matter."""
    meta, body = parse_skill(text)
    if meta.get("id") == sid:
        return text
    meta = {"id": sid, **{k: v for k, v in meta.items() if k != "id"}}
    return skill_file(meta, body)


def skill_file(meta: dict[str, Any], body: str) -> str:
    """A SKILL.md's text again, from its front matter and body as `parse_skill` gives them."""
    return f"{front_matter(meta)}\n{body.lstrip()}"


def front_matter(meta: dict[str, Any]) -> str:
    """Front matter for a SKILL.md: `key: value` lines, and lists as `- item` lines."""

    def quote(v: Any) -> str:
        if isinstance(v, dict):
            return json.dumps(v, ensure_ascii=False)
        v = str(v)
        return json.dumps(v, ensure_ascii=False) if re.search(r"[:#\n\"'\[\]]", v) else v

    lines = ["---"]
    for k, v in meta.items():
        if v is None or v == "":
            continue
        if isinstance(v, list):
            if v:
                lines.append(f"{k}:")
                lines += [f"  - {quote(x)}" for x in v]
        else:
            lines.append(f"{k}: {quote(v)}")
    return "\n".join([*lines, "---", ""])


def skill_entries(value: Any) -> list[dict[str, Any]]:
    """A `skills` value's entries: {"kind": "skill" | "catalogue", "ref", "children"}."""
    out = []
    for v in value or []:
        if isinstance(v, dict) and v.get("kind") in ("skill", "catalogue") and v.get("ref"):
            out.append(
                {"kind": v["kind"], "ref": str(v["ref"]), "children": v.get("children", True)}
            )
    return out


LOAD_SKILL = "load_skill"


def load_skill_schema(skills: list[Skill]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": LOAD_SKILL,
            "description": "Read a skill's instructions before doing what it's for.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "enum": [s.name for s in skills]}},
                "required": ["name"],
            },
        },
    }


def skills_prompt(skills: list[Skill]) -> str:
    lines = "\n".join(f"- {s.name}: {s.description}" for s in skills)
    return (
        "You have skills: instructions for particular jobs. Before doing one of these jobs, "
        f"call {LOAD_SKILL} with the skill's name and follow what it says.\n{lines}"
    )
