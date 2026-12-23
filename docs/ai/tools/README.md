# Tools and approvals

> Status: Implemented (`agents/tools.py`, `approvals.py`, `reach.py` and `arguments.py`, `nodes/agents/tools.py` and `nodes.py`, `passed.py`).

A **tool** is something an agent's model can call: a node, or a workflow. This folder covers how nodes and workflows become tools, how an agent is given them, and approving the calls that change things or read what a model shouldn't have unasked. How agents use them is [agents/](../agents/README.md).

- [Workflows as tools](workflows-as-tools.md): a workflow asset as a tool, its schema and its side effects.
- [Nodes as tools](nodes-as-tools.md): one node as a tool, the inputs a user can set, and an agent picking nodes itself.
- [Choosing tools](choosing-tools.md): the `tools` socket type, the picker, and the nodes that build sets of tools.
- [Approving side effects](approving.md): the approval settings, asking, and why *Never Ask* is only the user's to set.
- [Asking before reading](asking-before-reading.md): a call asks before reading outside the files folder, this machine or the local network, or a secret.

## Open questions

- None for now.
