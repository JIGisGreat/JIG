"""A project's settings (docs/library/projects.md#settings): its variables and default models,
edited in Preferences with the project chosen, or by a run's nodes in its project. Reading them
for runs is `OperationsBase.environ` and `settings`."""

from __future__ import annotations

from typing import Any

from ..environment import InvalidVariable
from ..projects import Project, ProjectSettings
from ..projects import settings as overriding
from ..types import DEFAULT_KINDS
from .base import Cause, Invalid, NotFound, OperationsBase, by_run_or_agent


class ProjectSettingsOps(OperationsBase):
    def _settings_of(self, project: str | None, cause: Cause | None = None) -> Project | None:
        """The project whose settings a change is to: a run's or an agent's own, so nodes in a
        project change it and not Preferences; otherwise `project`, as Preferences chose it.
        None for Preferences'."""
        key = (cause or {}).get("project") if by_run_or_agent(cause) else project
        if not key:
            return None
        p = self.projects.get(str(key))
        if p is None:
            raise NotFound("no project {key}", key=repr(key))
        if p.type != "project":
            raise Invalid("“{name}” is a collection: its project's settings are used", name=p.name)
        return p

    def _describe_in(self, p: Project, name: str) -> dict[str, Any]:
        """A variable as Preferences shows it with the project chosen: the project's value when
        it sets one (`source` is `project`), Preferences' otherwise, which `preferences` gives
        either way. `engine`: the engine's alone, which the project can't set."""
        mine = self.environment.describe(name)
        own = p.settings.environment
        opened = self.overrides.get(p.key) or overriding.Opened()
        marked = name in p.settings.secret_variables
        out = {
            **mine,
            "preferences": None if mine["locked"] else mine["value"],
            "engine": overriding.engine_only(name),
            "secret": mine["secret"] or marked,
            "marked": marked if name in own else mine["marked"],
        }
        if name in own:
            locked = name in opened.locked
            out.update(
                value=None if locked else opened.variables.get(name),
                source="project",
                locked=locked,
                restart=False,
            )
        return out

    def _project_variables(self, p: Project) -> list[dict[str, Any]]:
        names = {v["name"] for v in self.environment.list()} | set(p.settings.environment)
        return [self._describe_in(p, n) for n in sorted(names)]

    def _put_settings(
        self, p: Project, s: ProjectSettings, message: str, cause: Cause | None, **fields: Any
    ) -> None:
        self.projects.put(p.model_copy(update={"settings": s}))
        self._done(f"{message} in “{p.name}”", cause, project={"key": p.key, "name": p.name})
        self._changed("projects", key=p.key, action="updated")
        for what, value in fields.items():
            self._changed(what, project=p.key, **({"name": value} if value else {}))

    def _change_project_variable(
        self,
        p: Project,
        name: str,
        how: str,
        value: str | None,
        secret: bool | None,
        cause: Cause | None,
    ) -> dict[str, Any]:
        """Set (`how` set), unset (remove) or forget (reset) a project's variable."""
        try:
            if how == "reset":
                s = overriding.without_variable(p.settings, name)
            else:
                s = overriding.with_variable(
                    p.id,
                    p.settings,
                    name,
                    value if how == "set" else None,
                    secret,
                    self.environment.is_secret,
                    self.environment.key,
                    self.environment.sealing(),
                )
        except InvalidVariable as e:
            raise Invalid(str(e)) from e
        said = {"set": "Set", "remove": "Removed", "reset": "Used Preferences' for"}[how]
        self._put_settings(p, s, f"{said} the environment variable {name}", cause, environment=name)
        return self._describe_in(self.projects.get(p.id) or p, name)

    # ── Default models ────────────────────────────────────────────────────────

    def _set_project_default(
        self, p: Project, kind: str, model: str, cause: Cause | None
    ) -> dict[str, str]:
        if kind not in DEFAULT_KINDS:
            raise Invalid(
                "there's no kind of model {kind}: they're {list}",
                kind=repr(kind),
                list=", ".join(DEFAULT_KINDS),
            )
        given = {**p.settings.default_models, kind: model.strip()}
        s = p.settings.model_copy(update={"default_models": {k: v for k, v in given.items() if v}})
        said = (
            f"Set the default {kind} model to “{model.strip()}”"
            if model.strip()
            else f"Used Preferences' default {kind} model"
        )
        self._put_settings(p, s, said, cause, connections=None)
        return s.default_models

    # ── The account's key (docs/architecture/sign-in/secrets.md#secrets) ────────────────

    def reseal_projects(self, old: bytes, new: bytes) -> None:
        """Every project's secrets sealed again with a new data key, as Preferences' are."""
        for p in self.projects.all().values():
            if any(isinstance(v, overriding.Sealed) for v in p.settings.environment.values()):
                s = overriding.resealed(p.id, p.settings, old, new)
                self.projects.put(p.model_copy(update={"settings": s}))
