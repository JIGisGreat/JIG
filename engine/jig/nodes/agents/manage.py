"""Agents as data (docs/ai/agents/agents.md), through the same operations as the Agents editor."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import (
    AGENT,
    FIELDS,
    changes_with,
    description_field,
    icon_colour_field,
    icon_field,
    name_field,
)
from .tools import APPROVAL, NEVER

# An agent's Voice: one of Speak Text's, by key, from the media pack's suggestions.
VOICE = (
    "The voice its replies are read aloud in: one of Speak Text's by key (freya, easton); "
    "empty for Phonon's default"
)


@suggestions("agents")
async def agent_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": a["key"], "label": a["name"]} for a in ops.list_agents()]


@suggestions("behaviours")
async def behaviours(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = []
    for a in ops.list_assets():
        if a["type"] == "workflow" and a.get("usage") == "behaviour":
            found.append({"value": a["key"], "label": a["name"]})
    return found


@node("agents.list", label="List Agents", category="Agents", cache=False)
class ListAgents(Node):
    """The agents: each one's key, name, behaviour, settings and description."""

    agents_out = Output("json", id="agents", name="Agents")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_agents()
        return {"agents": found, "count": len(found)}


@node(
    "agents.create",
    label="Create Agent",
    category="Agents",
    side_effects="Adds an agent",
    version=2,
)
class CreateAgent(Node):
    """A new agent on a behaviour (the default one when empty), with its model, system
    prompt (or a prompt asset, with a socket per variable) and tools. Outputs its key."""

    agent_name = Input(str, id="name", name="Name", default="Agent", description="The agent's name")
    behaviour = Input(
        str,
        suggest="behaviours",
        description="A behaviour, a workflow asset's key from List Assets; empty for the default",
    )
    model = Input(
        "model",
        subtype="chat",
        description="The model it chats with; empty uses the default chat model",
    )
    system = Input(
        str,
        multiline=True,
        name="System Prompt",
        description="Its instructions, sent before every conversation",
    )
    prompt = Input(
        str,
        suggest="prompts",
        description="A prompt's key, from List Prompts, used as its System Prompt instead; empty "
        "uses the text",
    )
    variables = Items(
        types=["string", "float", "int", "bool", "json", "any"],
        item_name="Variable",
        description="A socket per variable of its prompt, named as the variable",
        follows="prompt",
        reads="prompt",
    )
    tools = Input("tools")
    tool_approval = Input(
        "enum",
        options=APPROVAL,
        default="default",
        description="How its tools set to Default ask before changing things",
        typed_only=NEVER,
    )
    skills = Input("skills")
    greeting = Input(
        str, multiline=True, description="What its new chats open with; empty for nothing"
    )
    voice = Input(str, default="", suggest="voices", description=VOICE)
    description = Input(
        str,
        multiline=True,
        description="What it's for, shown where it's listed and to agents that use it as a tool",
    )
    agent = Output(str)

    def run(
        self,
        name,
        behaviour,
        model,
        system,
        prompt,
        variables,
        tools,
        tool_approval,
        skills,
        greeting,
        voice,
        description,
    ) -> dict:
        data: dict[str, Any] = {
            "name": name,
            "values": {
                "agent_model": model,
                "agent_system": system,
                "agent_tools": tools or [],
                "agent_skills": skills or [],
            },
            "prompt": prompt.strip() or None,
            "prompt_variables": variables if prompt.strip() else {},
            "tool_approval": tool_approval,
            "greeting": greeting,
            "voice": voice,
            "description": description,
        }
        if behaviour.strip():
            data["behaviour"] = behaviour.strip()
        made = self.ctx.ops.create_agent(data, self.ctx.cause)
        return {"agent": made["key"]}


@node("agents.update", label="Update Agent", category="Agents", side_effects="Changes an agent")
class UpdateAgent(Node):
    """Change an agent: the fields picked as sockets, and Changes, what to set (name, behaviour,
    greeting, voice, one of Speak Text's by key or empty for Phonon's default, description,
    prompt, a prompt asset's key as its System Prompt or null for the text;
    prompt_variables, its variables by name, a null value going back to the prompt's default;
    tool_approval, default, ask, once or never for its tools set to Default; icon, an Iconify name,
    and icon_colour, primary, accent or #rrggbb, either null for none; properties, its notes; and
    values by input id, such as agent_model or agent_system, a null value going back to
    the behaviour's). Outputs its key."""

    agent = Input(str, suggest="agents", description=AGENT)
    changes = Input(
        "json",
        default={},
        approvals_inside=True,
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("agent"),
            Input(
                str,
                id="behaviour",
                default="",
                suggest="behaviours",
                description="A behaviour, a workflow asset's key from List Assets",
            ),
            Input(
                str,
                id="prompt",
                default="",
                suggest="prompts",
                description="A prompt's key, from List Prompts, used as its System Prompt; empty "
                "uses the text",
            ),
            Input(
                "json",
                id="prompt_variables",
                default={},
                description="Its prompt's variables by name, a null value going back to the "
                "prompt's default",
            ),
            Input(
                "enum",
                id="tool_approval",
                options=APPROVAL,
                default="default",
                description="How its tools set to Default ask before changing things",
                typed_only=NEVER,
            ),
            Input(
                str,
                id="greeting",
                default="",
                multiline=True,
                description="What its new chats open with; empty for nothing",
            ),
            Input(str, id="voice", default="", suggest="voices", description=VOICE),
            description_field("agent"),
            icon_field(),
            icon_colour_field(),
            Input(
                "json",
                id="values",
                default={},
                approvals_inside=True,
                description="Its behaviour's input values by id (agent_model, agent_system), "
                "merged; a null value goes back to the behaviour's",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="agent", name="Agent")

    def run(self, agent: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, ("prompt", "icon", "icon_colour"))
        done = self.ctx.ops.update_agent(agent.strip(), changes, self.ctx.cause)
        return {"agent": done["key"]}


@node("agents.delete", label="Delete Agent", category="Agents", side_effects="Deletes an agent")
class DeleteAgent(Node):
    """Delete an agent. Its chats stay, and ask for another. Outputs its key."""

    agent = Input(str, suggest="agents", description=AGENT)
    out = Output(str, id="agent", name="Agent")

    def run(self, agent: str) -> dict:
        return {"agent": self.ctx.ops.delete_agent(agent.strip(), self.ctx.cause)}


@node("agents.size", label="Agent Size", category="Agents", cache=False)
class AgentSize(Node):
    """What an agent sends its model with every call, before the conversation: its system
    prompt, its tools' schemas and its skills' list, roughly in tokens, and each part in
    characters."""

    agent = Input(str, suggest="agents", description=AGENT)
    tokens = Output(int)
    parts = Output("json")

    def run(self, agent: str) -> dict:
        got = self.ctx.ops.agent_size(agent.strip())
        return {"tokens": got["tokens"], "parts": got}
