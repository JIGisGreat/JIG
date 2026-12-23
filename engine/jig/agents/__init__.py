"""Agents, tools, skills and approvals (docs/ai/agents/README.md, tools.md and skills.md).

- An **agent** is an asset (`data/agents/<id>.json`, key `agent:<id>`): a behaviour by link
  key and the values of its inputs (model, system prompt, tools, skills, and the behaviour's own),
  as a group instance is of a definition.
- A **tool entry** is one item of a `tools` value: a node type, a workflow asset, an agent, a node
  category, an asset catalogue, or an MCP server's tool or all of them, with the inputs the user
  set and its approval setting. Resolving entries gives **tools**, each with the schema a model
  is sent. Every tool runs as a workflow: a node tool is a workflow of one node built here
  (`node_workflow`), and an MCP tool one of Call MCP Tool (`mcp_tools.py`), so there's one way
  of running them (docs/ai/tools/nodes-as-tools.md).
- A **skill** is a folder in `data/skills/` with a `SKILL.md` (front matter with a name and a
  description, then instructions), in the Agent Skills layout.
- An **approval** is a question to the user about a tool call with side effects, or one that
  would read outside the files folder or be given a secret, answered in the chat or the queue
  (docs/ai/tools/approving.md); and any with side effects once the agent has read
  something from outside (`untrusted.py`, docs/architecture/safeguards/untrusted-content.md).

`Operations` holds the operations over these; this module holds the models and the logic that
doesn't need the engine.
"""

from ..storage import PICTURE_LIMIT, PICTURE_TYPES
from .approvals import ANSWERS, USER_ANSWERS, Approval, Calling, scope_of
from .argument_types import typed_arguments
from .arguments import (
    NUMBER_LIMITS,
    argument,
    broken_arguments,
    input_hints,
    json_args,
    missing_arguments,
    plural_arguments,
    unknown_arguments,
)
from .mcp_tools import mcp_tool, model_name, schema_inputs
from .params import (
    Param,
    Socket,
    described,
    fillable,
    interface_inputs,
    interface_params,
    param_schema,
    params_from,
    snake,
    unique,
)
from .reach import outside_files, paths_named, reaches, read_outside
from .skills import (
    LOAD_SKILL,
    SKILL_LICENCE,
    SKILL_PREFIX,
    Skill,
    SkillStore,
    front_matter,
    load_skill_schema,
    parse_skill,
    read_skill,
    skill_entries,
    skill_file,
    skill_of,
    skill_text,
    skill_with_id,
    skills_prompt,
    tool_entries,
    tool_items,
)
from .store import (
    AGENT_FORMAT,
    AGENT_PREFIX,
    DEFAULT_BEHAVIOUR,
    PICTURES,
    Agent,
    AgentStore,
    Property,
    agent_id,
)
from .tools import (
    AGENT_PARAMS,
    AGENT_SKIP,
    APPROVALS,
    CURRENT_TOOLS,
    RESULT_LIMIT,
    SELF_APPROVING,
    Tool,
    ToolEntry,
    by_name,
    entries,
    node_tool,
    node_workflow,
    own_outputs,
    result_text,
    self_approving,
)
from .untrusted import Untrusted, address_place, host_of, host_place, mail_read, place_key

__all__ = [
    "AGENT_FORMAT",
    "AGENT_PARAMS",
    "AGENT_PREFIX",
    "AGENT_SKIP",
    "ANSWERS",
    "USER_ANSWERS",
    "APPROVALS",
    "Agent",
    "AgentStore",
    "Approval",
    "Calling",
    "reaches",
    "read_outside",
    "outside_files",
    "paths_named",
    "Untrusted",
    "host_of",
    "address_place",
    "host_place",
    "place_key",
    "mail_read",
    "CURRENT_TOOLS",
    "DEFAULT_BEHAVIOUR",
    "LOAD_SKILL",
    "NUMBER_LIMITS",
    "PICTURES",
    "PICTURE_LIMIT",
    "PICTURE_TYPES",
    "Param",
    "Property",
    "RESULT_LIMIT",
    "SELF_APPROVING",
    "SKILL_LICENCE",
    "SKILL_PREFIX",
    "Skill",
    "SkillStore",
    "Socket",
    "Tool",
    "ToolEntry",
    "agent_id",
    "argument",
    "by_name",
    "described",
    "entries",
    "fillable",
    "front_matter",
    "input_hints",
    "interface_inputs",
    "interface_params",
    "json_args",
    "load_skill_schema",
    "node_tool",
    "node_workflow",
    "own_outputs",
    "param_schema",
    "params_from",
    "parse_skill",
    "plural_arguments",
    "read_skill",
    "skill_of",
    "result_text",
    "scope_of",
    "self_approving",
    "skill_entries",
    "skill_file",
    "skill_text",
    "skill_with_id",
    "skills_prompt",
    "snake",
    "tool_entries",
    "tool_items",
    "unique",
    "missing_arguments",
    "broken_arguments",
    "mcp_tool",
    "model_name",
    "schema_inputs",
    "unknown_arguments",
    "typed_arguments",
]
