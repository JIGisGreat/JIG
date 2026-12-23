"""Sets of skills for the Agent node, and skills as data (docs/ai/skills/README.md)."""

from typing import Any

from ... import agents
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
    name_field,
    tag_list,
)

SKILL = "A skill's key (skill:<id>), from List Skills"


@suggestions("skills")
async def skill_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": s["key"], "label": s["name"]} for s in ops.skill_assets()]


@node("agents.skills", label="Skills", category="Agents", icon="lucide:book-open")
class Skills(Node):
    """Skills picked from the library (docs/ai/skills/README.md)."""

    picked = Input("skills", id="skills", name="Skills")
    out = Output("skills", id="skills", name="Skills")

    def run(self, skills: list[Any]) -> dict:
        return {"skills": agents.skill_entries(skills)}


@node("agents.skills_from_catalogue", label="Skills from Catalogue", category="Agents")
class SkillsFromCatalogue(Node):
    """Every skill in a catalogue."""

    catalogue = Input(
        str, suggest="catalogues", description="A catalogue's path or id, from List Catalogues"
    )
    sub_catalogues = Input(bool, default=True, description="Include the catalogues inside it too")
    skills = Output("skills")

    def run(self, catalogue: str, sub_catalogues: bool) -> dict:
        try:
            cat = self.ctx.ops.library.catalogue(catalogue.strip())
        except LookupError as e:
            raise Invalid("no catalogue {catalogue}", catalogue=repr(catalogue)) from e
        return {"skills": [{"kind": "catalogue", "ref": cat["id"], "children": sub_catalogues}]}


@node("agents.join_skills", label="Join Skills", category="Agents")
class JoinSkills(Node):
    """Sets of skills combined in order."""

    sets = Input("skills", multi=True)
    skills = Output("skills")

    def run(self, sets: list[list[Any]]) -> dict:
        return {"skills": [e for s in sets for e in (s or [])]}


@node("agents.list_skills", label="List Skills", category="Agents", cache=False)
class ListSkills(Node):
    """The skills in the library: each one's key, name, description and where its SKILL.md is."""

    skills = Output("json")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.skill_assets()
        return {"skills": found, "count": len(found)}


@node(
    "agents.create_skill",
    label="Create Skill",
    category="Agents",
    side_effects="Adds a skill to the library",
)
class CreateSkill(Node):
    """A new skill: a folder in the library with a SKILL.md holding its name, description and
    instructions. Outputs its key."""

    skill_name = Input(str, id="name", name="Name", description="The skill's name")
    description = Input(str, multiline=True, description="When an agent should load it")
    instructions = Input(
        str, multiline=True, description="What an agent reads when it loads the skill, in Markdown"
    )
    skill = Output(str)

    def run(self, name: str, description: str, instructions: str) -> dict:
        made = self.ctx.ops.create_skill(name, description, instructions, self.ctx.cause)
        return {"skill": made["key"]}


@node(
    "agents.update_skill",
    label="Update Skill",
    category="Agents",
    side_effects="Changes a skill",
)
class UpdateSkill(Node):
    """Change a skill: the fields picked as sockets, and Changes, what to set (name, description,
    instructions, tools, catalogue (by id), tags, author, licence or copyright), null removing a
    field. Outputs its key."""

    skill = Input(str, suggest="skills", description=SKILL)
    changes = Input(
        "json",
        default={},
        approvals_inside=True,
        description="An object of the fields to set, as the node's description lists them; null "
        "removes one",
    )
    fields = Items(
        fields=[
            name_field("skill"),
            Input(
                str,
                id="description",
                default="",
                multiline=True,
                description="When an agent should load it",
            ),
            Input(
                str,
                id="instructions",
                default="",
                multiline=True,
                description="What an agent reads when it loads the skill, in Markdown",
            ),
            Input(
                "tools",
                id="tools",
                default=[],
                description="What it lends an agent that loads it, for the rest of the turn",
            ),
            catalogue_field(),
            *asset_fields(),
        ],
        description=FIELDS,
    )
    out = Output(str, id="skill", name="Skill")

    def run(self, skill: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, LIBRARY_NULLABLE)
        if "tags" in changes:
            changes["tags"] = tag_list(changes["tags"])
        done = self.ctx.ops.update_skill(skill.strip(), changes, self.ctx.cause)
        return {"skill": done["key"]}


@node("agents.get_skill", label="Get Skill", category="Agents", cache=False)
class GetSkill(Node):
    """A skill: its name, description, instructions, other files, the agents that use it and
    its size in tokens."""

    skill = Input(str, suggest="skills", description=SKILL)
    info = Output("json")
    instructions = Output(str)

    def run(self, skill: str) -> dict:
        got = self.ctx.ops.get_skill(skill.strip())
        return {"info": got, "instructions": got["instructions"]}


@node(
    "agents.delete_skill",
    label="Delete Skill",
    category="Agents",
    side_effects="Deletes a skill from the library",
)
class DeleteSkill(Node):
    """Delete a skill and its folder. Outputs its key."""

    skill = Input(str, suggest="skills", description=SKILL)
    deleted = Output(str, id="skill", name="Skill")

    def run(self, skill: str) -> dict:
        return {"skill": self.ctx.ops.delete_skill(skill.strip(), self.ctx.cause)}
