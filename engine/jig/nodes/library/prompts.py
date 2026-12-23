"""Prompt nodes (docs/ai/prompts.md). A prompt used as it's saved is a linked group, added
from the Add menu's assets with its variables as sockets; these nodes are for prompts chosen
while a workflow runs, and for changing the library."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ...settings import Settings
from ...suggest import suggestions
from ..common import (
    FIELDS,
    LIBRARY_NULLABLE,
    asset_fields,
    catalogue_field,
    changes_with,
    description_field,
    name_field,
    tag_list,
)

PROMPT = "A prompt's key (prompt:<id>) or id, from List Prompts"


@suggestions("prompts")
async def prompt_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": p["key"], "label": p["name"]} for p in ops.prompt_assets()]


@node("prompts.fill", label="Fill Prompt", category="Prompts", cache=False)
class FillPrompt(Node):
    """A prompt's text with its variables filled in from the Variables sockets, one per variable
    of the prompt chosen, and from Values (an object of variable name → value), a socket winning
    over Values; the rest take their defaults. To use one particular prompt, add it from the Add
    menu's assets instead: its variables become sockets."""

    prompt = Input(str, suggest="prompts", description=PROMPT)
    values = Input(
        "json",
        default={},
        description="An object of variable name → value, for those without a socket",
    )
    variables = Items(
        types=["string", "float", "int", "bool", "json", "any"],
        item_name="Variable",
        description="A socket per variable, named as the variable",
        follows="prompt",
        reads="prompt",
    )
    text = Output(str)

    def run(self, prompt: str, values: Any, variables: dict[str, Any]) -> dict:
        if values is not None and not isinstance(values, dict):
            raise Invalid("Values must be an object")
        filled = {**(values or {}), **variables}
        return {"text": self.ctx.ops.fill_prompt(prompt.strip(), filled)}


@node("prompts.list", label="List Prompts", category="Prompts", cache=False)
class ListPrompts(Node):
    """The prompts in the library: each one's key, name, description, variables and where its
    file is."""

    prompts = Output("json")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.prompt_assets()
        return {"prompts": found, "count": len(found)}


@node("prompts.get", label="Get Prompt", category="Prompts", cache=False)
class GetPrompt(Node):
    """A prompt: its name, description, template, variables, the workflows and agents that use
    it and its size in tokens."""

    prompt = Input(str, suggest="prompts", description=PROMPT)
    info = Output("json")
    template = Output(str)
    variables = Output("json")

    def run(self, prompt: str) -> dict:
        got = self.ctx.ops.get_prompt(prompt.strip())
        return {"info": got, "template": got["template"], "variables": got["variables"]}


@node(
    "prompts.create",
    label="Create Prompt",
    category="Prompts",
    side_effects="Adds a prompt to the library",
)
class CreatePrompt(Node):
    """A new prompt: a template in Format String's syntax (`{name}` for a variable). Variables
    lists their names, or objects with a name, type, default and description; placeholders not
    listed are string variables. Outputs its key."""

    prompt_name = Input(str, id="name", name="Name", description="The prompt's name")
    template = Input(
        str, multiline=True, description="The prompt's text, with {name} where each variable goes"
    )
    description = Input(str, multiline=True, description="What it's for")
    variables = Input(
        "json",
        default=[],
        description="Its variables: names, or objects with a name, type, default and description."
        " Empty: each {name} in the template is a string variable",
    )
    prompt = Output(str)

    def run(self, name: str, template: str, description: str, variables: Any) -> dict:
        made = self.ctx.ops.create_prompt(
            name, template, description, variables or [], self.ctx.cause
        )
        return {"prompt": made["key"]}


@node(
    "prompts.update",
    label="Update Prompt",
    category="Prompts",
    side_effects="Changes a prompt",
)
class UpdatePrompt(Node):
    """Change a prompt: the fields picked as sockets, and Changes, what to set (name, description,
    template, variables, catalogue (by id), tags, author, licence or copyright), null removing a
    field. Outputs its key."""

    prompt = Input(str, suggest="prompts", description=PROMPT)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them; null "
        "removes one",
    )
    fields = Items(
        fields=[
            name_field("prompt"),
            description_field("prompt"),
            Input(
                str,
                id="template",
                default="",
                multiline=True,
                description="The prompt's text, with {name} where each variable goes",
            ),
            Input(
                "json",
                id="variables",
                default=[],
                description="Its variables: names, or objects with a name, type, default and "
                "description",
            ),
            catalogue_field(),
            *asset_fields(),
        ],
        description=FIELDS,
    )
    out = Output(str, id="prompt", name="Prompt")

    def run(self, prompt: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, LIBRARY_NULLABLE)
        if "tags" in changes:
            changes["tags"] = tag_list(changes["tags"])
        done = self.ctx.ops.update_prompt(prompt.strip(), changes, self.ctx.cause)
        return {"prompt": done["key"]}


@node(
    "prompts.delete",
    label="Delete Prompt",
    category="Prompts",
    side_effects="Deletes a prompt from the library",
)
class DeletePrompt(Node):
    """Delete a prompt's file. Workflows that use it keep its sockets until it's back or made
    local. Outputs its key."""

    prompt = Input(str, suggest="prompts", description=PROMPT)
    deleted = Output(str, id="prompt", name="Prompt")

    def run(self, prompt: str) -> dict:
        return {"prompt": self.ctx.ops.delete_prompt(prompt.strip(), self.ctx.cause)}
