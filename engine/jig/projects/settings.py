"""A project's settings (docs/library/projects.md#settings): its overrides of Preferences'
environment variables, secrets sealed as Preferences' are, and of the default models.

They're never put in the engine's environment, since runs in two projects can run at once: each
run reads them through `Overrides`, which lays a project's over Preferences' for whoever asks in
it (`Operations.environ`, `Operations.settings`). Worked on here as data; the operations save
them in the project's record."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field, field_validator

from ..account import keys
from ..environment import (
    NAME,
    STARTUP_ONLY,
    SYSTEM_ONLY,
    Environment,
    InvalidVariable,
    users_only,
)
from ..types import DEFAULT_KINDS

if TYPE_CHECKING:
    from .store import ProjectStore

# JIG's own variables a project may set: those a run reads. The rest of JIG's are the engine's
# (where it listens and keeps its files, the queue, the database, models loaded on this machine),
# and so is TZ, which schedules read.
PROJECT_OWN = frozenset(
    {
        "JIG_TOOL_APPROVAL",
        "JIG_APPROVAL_TIMEOUT",
        "JIG_ASSET_AUTHOR",
        "JIG_ASSET_LICENCE",
        "JIG_ASSET_COPYRIGHT",
        "JIG_SEARCH_PROVIDER",
        "JIG_SEARXNG_URL",
        "JIG_TAVILY_API_KEY",
        "JIG_OLLAMA_LOCAL",
    }
)


def engine_only(name: str) -> bool:
    """A variable that's the engine's alone, which a project can't override."""
    upper = name.upper()
    return (
        name in STARTUP_ONLY
        or name in SYSTEM_ONLY
        or upper == "TZ"
        or (users_only(name) and upper not in PROJECT_OWN)
    )


def sealed_as(pid: str, name: str) -> str:
    """The name a project's secret is sealed under, so a value can't be moved to another
    project, or to Preferences."""
    return f"project:{pid}/{name}"


class Sealed(BaseModel):
    sealed: str


class ProjectSettings(BaseModel):
    # Name -> its value, None for one the project unsets, or its sealed value.
    environment: dict[str, str | Sealed | None] = Field(default_factory=dict)
    # The names the project marks secret, beside those that look secret.
    secret_variables: list[str] = Field(default_factory=list)
    # Kind -> model value.
    default_models: dict[str, str] = Field(default_factory=dict)

    @field_validator("environment")
    @classmethod
    def _environment(cls, v: dict[str, str | Sealed | None]) -> dict[str, str | Sealed | None]:
        for name in v:
            if not NAME.match(name) or engine_only(name):
                raise ValueError(f"a project can't set {name!r}")
        return dict(sorted(v.items()))

    @field_validator("secret_variables")
    @classmethod
    def _marked(cls, v: list[str]) -> list[str]:
        return sorted({n for n in v if NAME.match(n)})

    @field_validator("default_models")
    @classmethod
    def _defaults(cls, v: dict[str, str]) -> dict[str, str]:
        for kind in v:
            if kind not in DEFAULT_KINDS:
                raise ValueError(f"there's no kind of model {kind!r}")
        return {k: m.strip() for k, m in v.items() if m.strip()}

    def empty(self) -> bool:
        return not (self.environment or self.secret_variables or self.default_models)


@dataclass(frozen=True)
class Opened:
    """A project's settings as runs read them: its variables' values (None unsets one), those
    sealed that can't be opened yet, and its default models."""

    variables: dict[str, str | None] = field(default_factory=dict)
    locked: frozenset[str] = frozenset()
    default_models: dict[str, str] = field(default_factory=dict)


def opened(pid: str, s: ProjectSettings, key: bytes | None) -> Opened:
    values: dict[str, str | None] = {}
    locked: set[str] = set()
    for name, v in s.environment.items():
        if not isinstance(v, Sealed):
            values[name] = v
            continue
        try:
            if key is None:
                raise keys.WrongKey(name)
            values[name] = keys.unseal(key, sealed_as(pid, name), v.sealed)
        except keys.WrongKey:
            locked.add(name)
    return Opened(values, frozenset(locked), dict(s.default_models))


# ── Changing ──────────────────────────────────────────────────────────────────


def check_name(name: str, value: str | None = None) -> None:
    Environment.check(name, value)
    if engine_only(name):
        raise InvalidVariable(
            "{name} is the engine's, for every project: it's set in Preferences › Environment "
            "with All Projects chosen",
            name=name,
        )


def with_variable(
    pid: str,
    s: ProjectSettings,
    name: str,
    value: str | None,
    secret: bool | None,
    looks_secret: Callable[[str], bool],
    key: bytes | None,
    sealing: bool,
) -> ProjectSettings:
    """`s` with `name` set to `value` (None unsets it in the project), and marked secret or not
    when `secret` says. A secret is sealed with the account's key; locked, one can't be saved."""
    check_name(name, value)
    marked = set(s.secret_variables)
    if secret:
        marked.add(name)
    elif secret is not None:
        marked.discard(name)
    stored: str | Sealed | None = value
    if value is not None and (name in marked or looks_secret(name)):
        if key is not None:
            stored = Sealed(sealed=keys.seal(key, sealed_as(pid, name), value))
        elif sealing:
            raise InvalidVariable(
                "The secrets are locked: sign in, or unlock them with the password, to save {name}",
                name=name,
            )
    return ProjectSettings(
        environment={**s.environment, name: stored},
        secret_variables=sorted(marked),
        default_models=s.default_models,
    )


def without_variable(s: ProjectSettings, name: str) -> ProjectSettings:
    """`s` without its override of `name`, so Preferences' is used."""
    Environment.check(name)
    return s.model_copy(
        update={
            "environment": {k: v for k, v in s.environment.items() if k != name},
            "secret_variables": [n for n in s.secret_variables if n != name],
        }
    )


def resealed(pid: str, s: ProjectSettings, old: bytes, new: bytes) -> ProjectSettings:
    """Every secret sealed again with a new data key; one the old key doesn't open is dropped."""
    env: dict[str, str | Sealed | None] = {}
    for name, v in s.environment.items():
        if isinstance(v, Sealed):
            try:
                plain = keys.unseal(old, sealed_as(pid, name), v.sealed)
            except keys.WrongKey:
                continue
            v = Sealed(sealed=keys.seal(new, sealed_as(pid, name), plain))
        env[name] = v
    return s.model_copy(update={"environment": env})


def forgotten(s: ProjectSettings) -> tuple[ProjectSettings, list[str]]:
    """`s` without its sealed values, for a reset of the password that nothing opens them after:
    and their names."""
    gone = [n for n, v in s.environment.items() if isinstance(v, Sealed)]
    env = {n: v for n, v in s.environment.items() if n not in gone}
    return s.model_copy(update={"environment": env}), gone


def forget_sealed(folder: Path) -> list[str]:
    """Remove the sealed values from every project in `folder`, for `jig reset-password` without
    the recovery key, as `environment.forget_sealed` does Preferences': their names, as
    `<project>/<name>`."""
    from .store import ProjectStore

    store = ProjectStore(folder)
    names: list[str] = []
    for p in store.all().values():
        s, gone = forgotten(p.settings)
        if gone:
            store.put(p.model_copy(update={"settings": s}))
            names += [f"{p.name}/{n}" for n in gone]
    return names


# ── Reading, for runs ─────────────────────────────────────────────────────────


class Overrides:
    """Projects' settings opened, kept until a project's file changes or the key does: read for
    every setting a run reads, so a run in a project costs a file's time check."""

    def __init__(self, store: ProjectStore, environment: Environment):
        self.store = store
        self.environment = environment
        self._kept: dict[str, tuple[tuple[float, bytes | None], Opened]] = {}

    @staticmethod
    def scope(place: Mapping[str, str] | None) -> str | None:
        """The project a place names, by its key; None for none."""
        key = (place or {}).get("project") or ""
        return key if key.startswith("project:") else None

    def get(self, project: str | None) -> Opened | None:
        """A project's settings opened; None for no project, or one that's gone."""
        if project is None:
            return None
        pid = project.removeprefix("project:")
        when = self.store.updated(pid)
        if when is None:
            return None
        stamp = (when, self.environment.key)
        kept = self._kept.get(pid)
        if kept is not None and kept[0] == stamp:
            return kept[1]
        p = self.store.get(pid)
        found = opened(pid, p.settings, self.environment.key) if p else Opened()
        self._kept[pid] = (stamp, found)
        return found

    def environ(self, project: str | None) -> Mapping[str, str]:
        """The variables a run in `project` reads: Preferences', with the project's laid over
        them. One sealed that's locked is left out, never Preferences' given in its place."""
        base = self.environment.environ
        o = self.get(project)
        if o is None or not (o.variables or o.locked):
            return base
        env = dict(base)
        for name, value in o.variables.items():
            if value is None:
                env.pop(name, None)
            else:
                env[name] = value
        for name in o.locked:
            env.pop(name, None)
        return env
