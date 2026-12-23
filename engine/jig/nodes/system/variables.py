"""Environment variables. Their values never reach the log: the value sockets are secret
(docs/architecture/logging.md#values)."""

from typing import Any

from ...messages import Message, msg
from ...node import Input, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions

NAME = "A variable name, such as TZ"


# Where a variable's value comes from, as Preferences says it; one the system sets says nothing.
_SOURCES = {"added": msg("Added"), "changed": msg("Changed"), "removed": msg("Removed")}


@suggestions("variables")
async def variable_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    """The environment variables that are set, by name (never their values)."""
    return [
        {
            "value": v["name"],
            "label": v["name"],
            **({"detail": Message(_SOURCES[v["source"]])} if v["source"] in _SOURCES else {}),
        }
        for v in ops.list_variables()
        if v["value"] is not None
    ]


@node("system.list_variables", label="List Environment Variables", category="System", cache=False)
class ListVariables(Node):
    """The engine's environment variables, as the run's project sees them: each one's name,
    where it comes from (the system; added, changed or removed in JIG; or the project), whether
    it's only read when the engine starts (startup), whether a change is waiting for that
    (restart), whether it's a secret, and whether it's locked until someone signs in. Not their
    values; read those with Get Environment Variable."""

    variables = Output("json")
    names = Output("json")

    def run(self) -> dict:
        found = [
            {k: v[k] for k in ("name", "source", "startup", "restart", "secret", "locked")}
            for v in self.ctx.ops.list_variables(self.ctx.project)
        ]
        return {"variables": found, "names": [v["name"] for v in found]}


@node("system.get_variable", label="Get Environment Variable", category="System", cache=False)
class GetVariable(Node):
    """An environment variable's value, and whether it's set: the run's project's, when it sets
    one, otherwise Preferences'. One that isn't set gives an empty value. A secret fails while
    the secrets are locked, until someone signs in. An agent's call asks before it's given a
    secret's value."""

    name = Input(str, description=NAME)
    value = Output(str, secret=True)
    exists = Output(bool)

    def reaches(self, name: str) -> list[dict[str, str]]:
        """A secret's value, which a model's call asks before it's given
        (docs/ai/tools/asking-before-reading.md)."""
        n = name.strip()
        listed = self.ctx.ops.list_variables(self.ctx.project)
        return (
            [{"kind": "secret", "name": n}]
            if any(v["name"] == n and v.get("secret") for v in listed)
            else []
        )

    def run(self, name: str) -> dict:
        value = self.ctx.ops.get_variable(name.strip())
        return {"value": value or "", "exists": value is not None}


@node(
    "system.set_variable",
    label="Set Environment Variable",
    category="System",
    side_effects="Changes an environment variable",
)
class SetVariable(Node):
    """Set a variable, as Preferences does: saved in JIG's settings and given at once to the
    programs nodes run (docs/architecture/deployment/settings.md#settings). Outputs its name. A
    secret, by its name or marked with Secret, is sealed, and can't be set while the secrets are
    locked; Secret stays marked until the variable is reset. In a project, the project's is set,
    and Preferences' is left as it is (docs/library/projects.md#settings). JIG's own (JIG_*) are
    refused, and so are those that change what programs load or where they connect, such as PATH,
    LD_PRELOAD, HTTPS_PROXY and OLLAMA_HOST: only the user changes them, in Preferences
    (docs/architecture/deployment/settings.md#from-a-workflow)."""

    name = Input(str, description=NAME)
    value = Input(str, secret=True)
    secret = Input(bool, default=False, description="Seal it as a secret, whatever its name")
    variable = Output(str, id="name", name="Name")

    def run(self, name: str, value: str, secret: bool) -> dict:
        set_ = self.ctx.ops.set_variable(name.strip(), value, self.ctx.cause, secret or None)
        return {"name": set_["name"]}


@node(
    "system.remove_variable",
    label="Remove Environment Variable",
    category="System",
    side_effects="Changes an environment variable",
)
class RemoveVariable(Node):
    """Unset a variable. One the system sets stays unset until it's reset. In a project, it's
    unset in the project, whatever Preferences says."""

    name = Input(str, description=NAME)
    variable = Output(str, id="name", name="Name")

    def run(self, name: str) -> dict:
        return {"name": self.ctx.ops.remove_variable(name.strip(), self.ctx.cause)["name"]}


@node(
    "system.reset_variable",
    label="Reset Environment Variable",
    category="System",
    side_effects="Changes an environment variable",
)
class ResetVariable(Node):
    """Forget JIG's change to a variable: back to the system's value, or unset. In a project,
    the project's change is forgotten, and Preferences' value is used."""

    name = Input(str, description=NAME)
    variable = Output(str, id="name", name="Name")

    def run(self, name: str) -> dict:
        return {"name": self.ctx.ops.reset_variable(name.strip(), self.ctx.cause)["name"]}
