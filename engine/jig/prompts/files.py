"""A prompt's file: its front matter, template and variables, read and written."""

from __future__ import annotations

import json
import re
import string as _string
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ..storage import ID_PATTERN
from ..types import coerce

PROMPT_PREFIX = "prompt:"
# Format String's item types: a prompt's group fills its template with one.
TYPES = ("string", "float", "int", "bool", "json", "any")
# Placeholders name variables, so a variable's name is one.
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ICON = "lucide:message-square-quote"
# What an unset variable with no default fills in, by type.
EMPTY: dict[str, Any] = {"string": "", "float": 0.0, "int": 0, "bool": False}

_FRONT = re.compile(r"^---[ \t]*\n(.*?)\n?---[ \t]*\n?(.*)$", re.DOTALL)
# libyaml's parser where it's installed: every prompt is read to list them, and the pure Python
# one takes most of a millisecond each.
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
# Front matter is a few settings, so more than this isn't a prompt's. YAML's aliases are refused:
# one can repeat a value a billion times over in a few hundred bytes (a "billion laughs").
MAX_FRONT = 64 * 2**10


@dataclass
class Variable:
    id: str
    name: str
    type: str = "string"
    default: Any = None
    description: str = ""
    # Used in the template but not declared in the front matter.
    found: bool = False

    def dump(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name}
        if self.id != self.name:
            out["id"] = self.id
        if self.type != "string":
            out["type"] = self.type
        if self.default is not None:
            out["default"] = self.default
        if self.description:
            out["description"] = self.description
        return out

    def info(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "default": self.default,
            "description": self.description,
            "found": self.found,
        }


@dataclass
class Prompt:
    id: str
    name: str
    description: str
    template: str
    variables: list[Variable]
    meta: dict[str, Any]
    path: Path
    updated: float
    # What's wrong with the template ("Single '}' encountered…"), if anything.
    problem: str = ""

    @property
    def key(self) -> str:
        return f"{PROMPT_PREFIX}{self.id}"


# ── Files ────────────────────────────────────────────────────────────────────


def front_problem(text: str) -> str:
    """What's wrong with a prompt file's front matter that it isn't read: "long" (past
    `MAX_FRONT`), "aliases", or "" for nothing."""
    m = _FRONT.match(text)
    return _problem(m.group(1)) if m else ""


def _problem(front: str) -> str:
    if len(front) > MAX_FRONT:
        return "long"
    if "*" in front:  # an alias is `*name`
        try:
            if any(isinstance(t, yaml.AliasToken) for t in yaml.scan(front, Loader=_LOADER)):
                return "aliases"
        except yaml.YAMLError:
            return ""  # unreadable, which reading it finds
    return ""


def parse(text: str) -> tuple[dict[str, Any], str]:
    """A prompt file's front matter and template. Front matter that's unreadable, or that
    `front_problem` finds wrong, is none."""
    m = _FRONT.match(text)
    if not m:
        return {}, text
    try:
        meta = {} if _problem(m.group(1)) else yaml.load(m.group(1), Loader=_LOADER) or {}
    except yaml.YAMLError:
        meta = {}
    return (meta if isinstance(meta, dict) else {}), m.group(2)


def new_id() -> str:
    return uuid.uuid4().hex


def own_id(meta: dict[str, Any]) -> str | None:
    """The id a file's front matter gives, if it's a valid one."""
    pid = meta.get("id")
    return pid if isinstance(pid, str) and ID_PATTERN.fullmatch(pid) else None


def text(meta: dict[str, Any], template: str) -> str:
    """A prompt file: front matter (empty fields left out), then the template."""
    meta = {k: v for k, v in meta.items() if v not in (None, "", [])}
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=100)
    return f"---\n{front}---\n{template.strip()}\n"


# The widest a placeholder is padded to, and the most digits it's given: a spec past them
# (`{name:>1500000000}`) would take as much memory as it says.
MOST_WIDTH = 1000
# Python's format spec: fill and align, sign, z, #, 0, width, grouping, precision, type.
_SPEC = re.compile(r"(?:.?[<>=^])?[+\- ]?z?#?0?(\d*)[,_]?(?:\.(\d+))?[bcdeEfFgGnosxX%]?", re.S)


class _Formatter(_string.Formatter):
    """Format String's filling: a list, object, bool or null is written as JSON (`true`), not
    as Python writes it (`True`), and a spec then applies to that text. A placeholder is a name,
    and `[…]` only reads into a JSON value: never an attribute (`{name.__class__}`); a spec's
    width and precision are at most MOST_WIDTH."""

    def get_field(self, field_name: str, args: Any, kwargs: Any) -> tuple[Any, str]:
        first = re.match(r"[^.\[]*", field_name)
        assert first is not None  # it matches nothing at least
        value = self.get_value(first.group(), args, kwargs)
        at = first.end()
        while at < len(field_name):
            end = field_name.find("]", at)
            if field_name[at] != "[" or end < 0:
                raise ValueError(f"“{{{field_name}}}” reads an attribute: a placeholder is a name")
            key = field_name[at + 1 : end]
            if isinstance(value, dict):
                value = value[int(key) if key.isdigit() else key]
            elif isinstance(value, list) and key.isdigit():
                value = value[int(key)]
            else:
                raise ValueError(f"“{{{field_name}}}” reads into what isn't a JSON object or list")
            at = end + 1
        return value, first.group()

    def format_field(self, value: Any, format_spec: str) -> Any:
        if format_spec:
            m = _SPEC.fullmatch(format_spec)
            if m is None:
                raise ValueError(f"“{format_spec}” isn't a format spec Format String takes")
            if any(n and int(n) > MOST_WIDTH for n in m.groups()):
                raise ValueError(
                    f"“{format_spec}” is too wide: a width or precision is {MOST_WIDTH} at most"
                )
        if value is None or isinstance(value, (dict, list, bool)):
            value = json.dumps(value, ensure_ascii=False)
        return super().format_field(value, format_spec)


def format_text(template: str, values: dict[str, Any]) -> str:
    """The template with its placeholders filled from `values`, as Format String, prompts and
    automations' messages fill them. Raises KeyError for a name `values` hasn't (a mapping with
    `__missing__` can answer for one instead)."""
    return _Formatter().vformat(template, (), values)


def placeholders(template: str) -> list[str]:
    """The variable names the template uses, in order, each once, a spec's own (`{price:{width}}`)
    after the field it's in. Raises ValueError for a template Format String can't read, or a
    placeholder that isn't a name (`{}`, `{0}`, or the start of a JSON example, `{"a": 1}`),
    which couldn't be filled. The editor's twin is `placeholders` in
    `src/lib/utils/format_string.ts`; `test_prompts.py` runs both over the same templates."""
    out: list[str] = []

    def fields(text: str) -> list[tuple[str, str]]:
        try:
            parsed = list(_string.Formatter().parse(text))
        except ValueError as e:
            raise ValueError(f"{e}: write {{{{ and }}}} for braces in the text") from e
        return [(field, spec or "") for _, field, spec, _ in parsed if field is not None]

    def add(field: str) -> None:
        name = field.split(".")[0].split("[")[0]
        if not NAME.match(name):
            raise ValueError(
                f"“{{{field}}}” isn't a variable: write {{{{ and }}}} for braces in the text"
            )
        if name not in out:
            out.append(name)

    for field, spec in fields(template):
        add(field)
        # Python fills a spec's fields once, without looking inside theirs.
        for inner, _ in fields(spec) if "{" in spec else []:
            add(inner)
    return out


# A placeholder as far as `named` can tell from a template Format String can't read.
_FIELD = re.compile(
    r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)(?:\.[A-Za-z_]\w*|\[[^\]{}]*\])*(?:![rsa])?(?::[^{}]*)?\}"
)


def named(template: str) -> list[str]:
    """The names in the template's placeholders, read leniently: a template with a stray brace
    still has its variables, so a typo doesn't take sockets away from workflows using it."""
    out: list[str] = []
    for m in _FIELD.finditer(template):
        if m.group(1) and m.group(1) not in out:
            out.append(m.group(1))
    return out


def variables(meta: dict[str, Any], template: str) -> tuple[list[Variable], str]:
    """The declared variables (entries that can't be read are skipped), then the template's
    undeclared placeholders; and what's wrong with the template, if anything."""
    out: list[Variable] = []
    raw = meta.get("variables")
    for v in raw if isinstance(raw, list) else []:
        if isinstance(v, str):
            v = {"name": v}
        if not isinstance(v, dict):
            continue
        name = str(v.get("name") or "").strip()
        vid = str(v.get("id") or name).strip()
        if not NAME.match(name) or not ID_PATTERN.fullmatch(vid):
            continue
        if any(x.name == name or x.id == vid for x in out):
            continue
        type_ = str(v.get("type") or "string")
        out.append(
            Variable(
                id=vid,
                name=name,
                type=type_ if type_ in TYPES else "string",
                default=v.get("default"),
                description=str(v.get("description") or ""),
            )
        )
    try:
        used = placeholders(template)
        problem = ""
    except ValueError as e:
        used, problem = named(template), str(e)
    names = {v.name for v in out}
    ids = {v.id for v in out}
    for name in used:
        if name not in names and name not in ids:
            out.append(Variable(id=name, name=name, found=True))
    return out, problem


def check_variables(value: Any) -> list[dict[str, Any]]:
    """Variables as given to create or update a prompt, checked and in the file's form."""
    if not isinstance(value, list):
        raise ValueError("variables must be a list")
    out: list[dict[str, Any]] = []
    names: set[str] = set()
    ids: set[str] = set()
    for v in value:
        if isinstance(v, str):
            v = {"name": v}
        if not isinstance(v, dict):
            raise ValueError("each variable is an object with a name")
        name = str(v.get("name") or "").strip()
        if not NAME.match(name):
            raise ValueError(
                f"{name!r} can't be a variable's name: use letters, digits and _, "
                "not starting with a digit"
            )
        vid = str(v.get("id") or name).strip()
        if not ID_PATTERN.fullmatch(vid):
            raise ValueError(f"invalid variable id {vid!r}")
        if name in names or vid in ids:
            raise ValueError(f"there are two variables called {name!r}")
        names.add(name)
        ids.add(vid)
        type_ = str(v.get("type") or "string")
        if type_ not in TYPES:
            raise ValueError(f"a variable's type is one of {', '.join(TYPES)}, not {type_!r}")
        default = v.get("default")
        var = Variable(
            id=vid,
            name=name,
            type=type_,
            default=None if default in (None, "") else coerce(default, type_),
            description=str(v.get("description") or ""),
        )
        out.append(var.dump())
    return out


def with_id(raw: str, pid: str) -> str:
    """A prompt file's text with `pid` as the id in its front matter."""
    meta, body = parse(raw)
    if own_id(meta) == pid:
        return raw
    return text({"id": pid, **{k: v for k, v in meta.items() if k != "id"}}, body)


def read_prompt(path: Path) -> Prompt | None:
    """A prompt's file, or None if it can't be read."""
    if not path.is_file():
        return None
    try:
        raw = path.read_text()
        updated = path.stat().st_mtime
    except (OSError, ValueError):  # gone, or not text
        return None
    return prompt_of(raw, path, updated)


def prompt_of(raw: str, path: Path, updated: float = 0.0) -> Prompt:
    """A prompt from its file's text; `path` is where it's kept (its stem the id it has without
    one of its own): an asset library's are read from a package too
    (docs/library/assets.md#asset-libraries)."""
    meta, body = parse(raw)
    template = body.strip()
    found, problem = variables(meta, template)
    return Prompt(
        id=own_id(meta) or path.stem,
        name=str(meta.get("name") or path.stem),
        description=str(meta.get("description") or ""),
        template=template,
        variables=found,
        meta=meta,
        path=path,
        updated=updated,
        problem=problem,
    )
