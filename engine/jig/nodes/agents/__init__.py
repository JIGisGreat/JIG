"""Agent nodes (docs/ai/tools/choosing-tools.md#nodes,
docs/ai/skills/how-skills-work.md#nodes): sets of tools and skills for the Agent node, skills and
agents as data, node types as data for agents that pick their own, MCP servers
(docs/ai/mcp/servers.md#nodes) and their tools. The data nodes call the same operations as the
Agents and Skills editors and Preferences (docs/architecture/operations/README.md)."""

from . import agent_picture, manage, mcp, mcp_tools, nodes, skills, tools

MODULES = (tools, skills, nodes, manage, agent_picture, mcp, mcp_tools)
