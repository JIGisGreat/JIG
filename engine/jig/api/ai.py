"""Endpoints: agents, tools, skills, prompts and approvals (docs/ai/agents/README.md, tools.md,
skills.md and prompts.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import agents
from .common import Engine, op, the_users_only


class ToolsRequest(BaseModel):
    tools: list[Any] = Field(default_factory=list)


class NewSkill(BaseModel):
    name: str
    description: str = ""
    instructions: str = ""


class NewPrompt(BaseModel):
    name: str
    template: str = ""
    description: str = ""
    variables: list[Any] = []


class FillPrompt(BaseModel):
    values: dict[str, Any] = {}


class AgentPicture(BaseModel):
    # A picture file to copy into the agent's folder; null removes it.
    path: str | None = None


class ApprovalAnswer(BaseModel):
    # once | chat | always | deny
    answer: str


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/agents")
    def list_agents() -> dict:
        # The behaviour new agents start on, and new behaviours copy.
        return {**ops.agents_listed(), "default_behaviour": agents.DEFAULT_BEHAVIOUR}

    @app.get("/api/agents/{agent_id}")
    def get_agent(agent_id: str) -> dict:
        return op(ops.get_agent, agent_id)

    @app.post("/api/agents")
    def create_agent(body: dict[str, Any]) -> dict:
        return op(ops.create_agent, body)

    @app.patch("/api/agents/{agent_id}")
    def update_agent(agent_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_agent, agent_id, body)

    @app.delete("/api/agents/{agent_id}")
    def delete_agent(agent_id: str) -> dict:
        return {"key": op(ops.delete_agent, agent_id)}

    @app.get("/api/agents/{agent_id}/size")
    def agent_size(agent_id: str) -> dict:
        return op(ops.agent_size, agent_id)

    @app.put("/api/agents/{agent_id}/pictures/{slot}")
    def set_agent_picture(agent_id: str, slot: str, body: AgentPicture) -> dict:
        return op(ops.set_agent_picture, agent_id, slot, body.path)

    @app.get("/api/agents/{agent_id}/pictures/{name}")
    def agent_picture(agent_id: str, name: str) -> Response:
        path = op(ops.agent_picture, agent_id, name)
        # Named by their content, so a name always means the same picture.
        return Response(
            path.read_bytes(),
            media_type=agents.PICTURE_TYPES.get(path.suffix.lower(), "application/octet-stream"),
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )

    @app.post("/api/tools")
    async def describe_tools(body: ToolsRequest) -> dict:
        """What a `tools` value gives a model, for the tool picker
        (docs/ai/tools/choosing-tools.md), the MCP servers it names reached first."""
        await ops.reach_mcp(body.tools)
        return {"tools": ops.tools_info(body.tools)}

    @app.post("/api/skills")
    def create_skill(body: NewSkill) -> dict:
        return op(ops.create_skill, body.name, body.description, body.instructions)

    @app.get("/api/skills/{skill_id}")
    def get_skill(skill_id: str) -> dict:
        return op(ops.get_skill, skill_id)

    @app.patch("/api/skills/{skill_id}")
    def update_skill(skill_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_skill, skill_id, body)

    @app.delete("/api/skills/{skill_id}")
    def delete_skill(skill_id: str) -> dict:
        return {"key": op(ops.delete_skill, skill_id)}

    # ── Prompts (docs/ai/prompts.md) ──────────────────────────────────

    @app.post("/api/prompts")
    def create_prompt(body: NewPrompt) -> dict:
        return op(ops.create_prompt, body.name, body.template, body.description, body.variables)

    @app.get("/api/prompts/{prompt_id}")
    def get_prompt(prompt_id: str) -> dict:
        return op(ops.get_prompt, prompt_id)

    @app.patch("/api/prompts/{prompt_id}")
    def update_prompt(prompt_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_prompt, prompt_id, body)

    @app.delete("/api/prompts/{prompt_id}")
    def delete_prompt(prompt_id: str) -> dict:
        return {"key": op(ops.delete_prompt, prompt_id)}

    @app.post("/api/prompts/{prompt_id}/fill")
    def fill_prompt(prompt_id: str, body: FillPrompt) -> dict:
        return {"text": op(ops.fill_prompt, prompt_id, body.values)}

    @app.get("/api/approvals")
    def approvals() -> dict:
        return {"approvals": ops.list_approvals()}

    @app.post("/api/approvals/{approval_id}")
    async def answer_approval(request: Request, approval_id: str, body: ApprovalAnswer) -> dict:
        # A token is how MCP clients and scripts reach JIG: one that could answer could approve
        # its own calls (docs/ai/tools/approving.md).
        the_users_only(request, "answer an approval")
        return op(ops.answer_approval, approval_id, body.answer)
