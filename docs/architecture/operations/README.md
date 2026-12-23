# Operations

> Status: Implemented. Planned features list their operations and nodes in their own documents.

Every capability the UI has over the user's data is an **operation**: one method in the engine, with an endpoint and a node, or a stated reason for having no node. A test keeps it so. This is how JIG keeps everything the UI can do available to workflows, and so to agents and automations ([PHILOSOPHY.md](../../PHILOSOPHY.md#everything-the-ui-can-do-a-workflow-can-do)).

Every change an operation makes is logged with its cause and announced, so every view of the data stays current, whoever made the change. A few things are the user's alone, and deliberately have no node.

## Its pages

- [How operations work](how-it-works.md): the rule, what an operation is and the three ways it's reached, how modules, endpoints and nodes fit together, how views are kept current, what isn't an operation, and the exceptions that are the user's alone.
- [Where things stand](parity.md): the parity table, every capability with its UI, endpoints and nodes.
- [Operations on the window](window.md): the operations that reach the window: Find Anything, Show, Notify and Play Sound.
