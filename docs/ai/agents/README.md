# Agents, behaviours and chats

> Status: Implemented (`agents/`, `chats/`, the `nodes/agents/` pack, `nodes/ai/agent.py` and `nodes/library/chats.py` and `chat_folders.py`).

An agent is a model that can call **tools**, and JIG's tools are **nodes and workflows**. Everything the user can do in JIG has a node ([architecture/operations/README.md](../../architecture/operations/README.md)), so a node can be handed to an agent as it is, and a workflow built from nodes, marked as an asset with a good description, is a tool for anything that takes more than one step. Either way the tool runs as a workflow: a node tool is a workflow of one node ([tools/nodes-as-tools.md](../tools/nodes-as-tools.md)). The more of JIG is reachable from nodes, the more an agent can do.

How an agent works is also a workflow, its **behaviour**: a chat turn runs it, and the user can open and change it like any other. JIG ships a default one ([library/sharing/defaults.md](../../library/sharing/defaults.md)). There is no hidden agent loop in the Chat editor. So an agent is a behaviour plus its settings, and a behaviour uses skills, workflows and tools: **Agent › Behaviour › Skill / Workflow / Tool**.

Three things, each an existing pattern ([PHILOSOPHY.md](../../PHILOSOPHY.md#modularity)):

| Thing | What it is | Pattern |
|---|---|---|
| **Behaviour** | A workflow whose usage is *Behaviour*: it takes a chat turn and returns a reply | A workflow with a known interface, like Blender's node-group usages |
| **Agent** | A named, configured agent: a behaviour and the values of its inputs (model, system prompt, tools…) | An instance of that behaviour, as a group instance is of a definition |
| **Chat** | A conversation with an agent | Records in the database; each message runs the agent's behaviour once |

How nodes and workflows become tools, and approvals, are [tools/README.md](../tools/README.md); the skill and prompt asset kinds are [skills/](../skills/README.md) and [prompts.md](../prompts.md). What a model is sent each turn is [context.md](../context.md). The editors are in [editors/chat/README.md](../../editors/chat/README.md).

## Its pages

- [Behaviours](behaviours.md): what makes a workflow a behaviour, the Agent Input and Agent Output nodes, and the Agent node that runs a model with tools.
- [Agents](agents.md): an agent's file and settings, its memory as a graph, the tasks it keeps, and the agents and workflows JIG ships.
- [Chats](chats.md): how a chat is kept, sending a message and saving the reply, temporary chats, and the nodes for agents and chats.

## Open questions

- **A turn of several steps** (review Q8): understand the message, choose who helps, build their context, do the work, draft a reply, say it in the agent's voice, every turn building its context afresh. The parts are built (Dynamic Context, skills lending tools, [context.md](../context.md)); a behaviour shipped as these steps waits.
- Duplicating chats: see [editors/chat/README.md](../../editors/chat/README.md#open-questions).
