# Philosophy

> Status: **Living**. The principles every feature follows. When a design choice is unclear, the answer should follow from here; if it doesn't, add to this document.

## What JIG is

**JIG is a local workbench for you and your agents.** Build workflows in a node editor, then run them by hand, on a schedule, from a dashboard or a button, or hand them to an agent as tools.

Everything JIG can do, a workflow can do, and everything a workflow can do, an agent can use:

- every action in the UI is a node ([Everything the UI can do](#everything-the-ui-can-do-a-workflow-can-do));
- nodes and workflows are an agent's tools;
- an agent's way of working is itself a workflow the user can open and change ([Agents are workflows](#agents-are-workflows)).

The user and their agents work with the same tools.

**Workflows are the unit of everything.** A workflow is built in the node editor and run by hand. Marked as an asset, it becomes a node in other workflows. The same workflow can be run by an automation, feed a dashboard widget, act on a button, or be handed to a model as a tool. Each new feature is another way to start, combine or show workflows, not a separate system with its own logic.

**Inspired by Blender.** JIG's node editor and its window are inspired by **Blender's**. They look and work much like Blender's on purpose:

- Every value on a node is a socket that can be driven by a connection.
- Only what feeds the **Group Output** is evaluated.
- Groups are **reusable definitions with instances**, not copy-pasted subgraphs.

The long-term aim is that there's no kind of work a user couldn't do in JIG: a workbench that gives them what they need, instead of sending them to another program.

### The name

A jig is a tool a woodworker or machinist builds to make a repeated job quick and exact. It's made once, then used as often as the job comes up. A workflow is that: an afternoon in the node editor, then a field and a button ([Build once, use simply](#build-once-use-simply)). The letters stand for *JIG is Great*, a recursive acronym, which is the joke underneath. It's written JIG; the command and the Python package are `jig`.

## Get out of the way

Nothing that should be simple should take a workaround. So:

- **The user's files are where the user keeps them.** Nodes read and write any path the user can, not one blessed folder ([architecture/deployment/running.md](architecture/deployment/running.md#files-and-storage)).
- **The basics are there.** Reading a file, joining text, looping, calling a model, saving a result: the nodes anyone would expect ship with JIG, rather than waiting for a plug-in.
- **Reuse is real.** A group is an instance of one definition. So a workflow used in ten places is changed once, and stays fast however deep it nests.
- **Long work is allowed.** Ten model calls in a row, or an hour-long run, is a normal workflow. The queue and the cache are there so it doesn't get in the way of everything else.
- **Iterating is fast.** Results are cached by their inputs, so changing the last step of a slow workflow reruns only what changed ([graph/execution/caching-and-live-runs.md](graph/execution/caching-and-live-runs.md#caching)).
- **What happened is visible.** Each run shows what every node did, with what values, and the log keeps it. So a result can be audited and a workflow revised ([editors/info.md](editors/info.md)).

## Graph principles

0. **When in doubt, do what Blender does.** Blender is the reference for the node editor and the window. If the documents don't cover a behaviour (an interaction, a shortcut, an edge case), copy Blender. Depart from it only on purpose, and record the reason in the document that covers it. Where Blender has no such editor, as for chat or tasks, the editor's document names another product to follow in the same way ([editors/window/editor-types.md](editors/window/editor-types.md)).
1. **Every input is connectable.** A node input is a socket with an inline widget. If the socket is unconnected, the widget's value is used. If it's connected, the widget is hidden and the incoming value is used. No step is needed to make a widget connectable. There are two exceptions: Blender's structural `Property` fields ([graph/nodes/writing-nodes.md](graph/nodes/writing-nodes.md#structural-properties)), and multi-input sockets, which join any number of links and, as in Blender, have no widget ([graph/nodes/special-sockets.md](graph/nodes/special-sockets.md#multi-input-sockets)).
2. **Pull-based evaluation from a single Group Output.** Execution starts at the Group Output and walks upstream. Nodes that don't contribute to it aren't run. The one exception is a behaviour: its outputs are split between Agent Output (the reply) and a Group Output (anything else), and both are pulled ([ai/agents/behaviours.md](ai/agents/behaviours.md)).
3. **Groups are instances.** Editing a group definition updates every instance. Making an instance *unique* copies its definition so it can be changed on its own.
4. **A workflow is a group, and a group is a workflow.** A workflow's Group Input sockets are its parameters, and its Group Output sockets are its results. Running a workflow from the API, an automation, a widget or a model is the same as calling a group. Placing a workflow inside another one makes it a group instance ([graph/groups.md](graph/groups.md)).

## Explicit, not implicit

- **Runs are explicit.** Something always asks for a run: the user, an automation, a widget, a model. Nothing evaluates in the background because a value changed. AI nodes are slow and can cost, so this is a deliberate departure from Blender's live evaluation.
- **No implicit side effects.** Results are shown and returned, then discarded. Saving, exporting, sending and running commands happen only through side-effect nodes the user wires in. Those have an output so they can be linked toward the Group Output, because a node that isn't linked there never runs ([graph/execution/running.md](graph/execution/running.md#group-output-semantics)).
- **Previews observe.** They show values that were computed anyway and never cause evaluation.
- **Nothing is hidden.** What a workflow, an agent or an import does is something the user can see: the graph, the run's steps, the log, the database. Convenience never means the user can't find out what happened.

## Modularity

JIG is built from a few concepts that combine. New features extend them rather than adding parallel ones. This is true of the tool and of the code.

**In the tool.** Nodes make groups, groups are workflows, workflows become assets, and assets are what everything else uses. Before designing a feature, look for the concept it extends:

| A new feature needs… | Reuse |
|---|---|
| Something reusable the user can pick from a list | An **asset** kind, with the shared metadata and catalogues ([library/assets.md](library/assets.md)) |
| Logic | A **workflow**, run by the engine like any other |
| Something with parameters, placed more than once | A **definition and instances**, like groups: an interface, and instances with their own values |
| Starting work without the user pressing Run | A **trigger** ([automation/triggers.md](automation/triggers.md)) |
| Typed values in a form | **Socket types** and their widgets, with the engine's conversions |
| A text template | **Format String**'s syntax and items |
| A list of things to show, filter and edit | The window's **editor** structure: header, toolbar (T), sidebar (N) |
| Reporting what happened | The **Info** log and toasts (`report()`, `ctx.log`) |
| Running work in order | The **run queue** |

**In the code.**

- **One implementation per capability.** Reading a file, saving a workflow, changing a catalogue or running a command is written once, in an engine module. Everything that needs it calls that module: the HTTP API, nodes, and agents through them ([architecture/operations/README.md](architecture/operations/README.md)).
- **The engine owns data; editors present it.** An editor holds view state (selection, scroll, the path into groups) and calls the engine for anything that reads or changes data. Logic that lives only in an editor can't be automated.
- **Editors are plug-ins to the window.** A new editor type is a component and an entry in `editors.ts`. It gets areas, headers, shortcuts, status-bar hints and saved state from the window ([editors/window/README.md](editors/window/README.md)).
- **The design system is the only source of controls.** Editors, nodes, panels and widgets use LIEBARRY components, extending one or adding one when nothing fits, so an improvement reaches every place at once.
- **Data is documents in known places.** Each kind of data the user writes is plain JSON in its own folder of a known location ([architecture/deployment/running.md](architecture/deployment/running.md#files-and-storage)). It's written atomically, with a `format` and `version` so it can be migrated, imported and exported. What accumulates rather than being written (chats, agent memory, search indexes, tables the user's workflows fill) goes in the database. JIG runs the database itself and keeps it in the same `data` location ([architecture/database/README.md](architecture/database/README.md)), and the user can see and edit it like anything else.
- **Generic over specific.** The editor draws nodes from descriptors and never knows about a particular node type. Other registries (operations, widget components, asset kinds) work the same way.

## Everything the UI can do, a workflow can do

Any action the user can take on their data in the UI has a node equivalent that uses the same code: loading and saving files, exporting, running terminal commands, managing workflows, assets, tasks and automations. So:

- **Anything can be automated.** A process the user repeats by hand can become a workflow, run by an automation or from a button.
- **Operations are repeatable.** A workflow records the steps, with their settings, and does them the same way every time.
- **Models can do what the user can.** Nodes and workflows are agents' tools ([ai/agents/README.md](ai/agents/README.md)). A capability without a node is a capability agents can't use.

This is Blender's model too: every button runs an *operator*, and Python scripts call the same operators. In JIG, the operator is an engine operation and the script is a workflow. [architecture/operations/README.md](architecture/operations/README.md) describes how; a planned feature's document lists its nodes.

There's one deliberate exception: **unlocking** a locked workflow is something only the user can do, in the UI. So workflows and agents can never undo a lock the user set ([graph/model.md](graph/model.md#locked-workflows)). Safety outranks parity there, and only there.

What doesn't need a node is pure view state: selection, zoom, which editor an area shows. Those belong to the window, not the user's data. Workflows can still drive the window (open a file in a Text Editor, show a dashboard), so a dashboard can work as an app. That's done through editor events, not data operations ([DECISIONS.md](DECISIONS.md#open-questions)).

## Build once, use simply

There are two ways to meet a workflow, and both matter.

- **Building** happens in the node editor, with everything exposed.
- **Using** happens wherever the result is wanted, without opening the graph: a form on a dashboard, a widget, a chat, a button, an automation.

A workflow that took an afternoon to build should take a field and a button to use. Features for using workflows (dashboards, widgets, forms, chat) are as much a part of JIG as the node editor, not an afterthought.

## Agents are workflows

An agent isn't a fixed loop with a system prompt. Its way of working is a **behaviour**, a workflow the user can open and change ([ai/agents/behaviours.md](ai/agents/behaviours.md)). The tools, skills, prompts and models it uses are assets like any other. So:

- **The user decides how an agent thinks.** The default behaviour is a simple chat loop, but a turn can just as well be several steps: one workflow working out what's being asked, others gathering what's needed, and the agent answering at the end.
- **Context is built, not just accumulated.** What a model sees each turn is the result of a workflow (compacting, trimming, retrieving), which the user can inspect and change. Managing context well is one of the things JIG is for.
- **Agents and workflows are the same kind of thing.** An agent can be a node in a workflow, a workflow can be an agent's tool, and the same run queue, cache, log and approvals apply to both.

## Local first, self-hosted, single-user

- JIG runs on the user's machine or a server they own, used from a browser. It belongs to one user. Sign-in ([architecture/sign-in/README.md](architecture/sign-in/README.md)) is there to keep others out when it's reachable beyond this machine, not to share it.
- AI is **local first**: models run on the user's hardware, managed in the app. The machine's limits (a GPU's memory shared by language and image models) are handled for the user rather than left to them.
- **One list of models.** Choosing a model doesn't mean knowing who provides it. The user picks from what's available, grouped by provider, and sees only models that fit what's being set (no image models for a chat agent). Local and external providers are alike from there ([ai/models/README.md](ai/models/README.md)).
- The user's data is files they own, in folders they can back up, copy and inspect, and a database kept in those folders. JIG runs the database itself rather than leaving a service to set up.

## Ready to use, open to change

- JIG ships with **default workflows and workspaces**, so a new user has something that works. They're ordinary files the user can change, delete or replace, not special built-ins ([library/sharing/README.md](library/sharing/README.md)).
- What a user makes can be **exported and imported**: workflows (with what they link), workspaces, and every other kind JIG keeps.
- Where JIG has a behaviour the user might want different, prefer making it a workflow the user can edit over adding a setting. An agent's chat loop, for example, is a default behaviour the user can change ([ai/agents/behaviours.md](ai/agents/behaviours.md)).
- **Honest about trust.** Workflows, agents and automations can run commands, write files and call tools, and no check makes that perfectly safe. JIG says so plainly. It shows what an import can reach before it arrives, and brings in anything that would run on its own (automations) switched off until the user turns it on ([library/sharing/README.md](library/sharing/README.md)).

## Acknowledgements

JIG stands on other people's work. Its node editor and window follow **Blender**'s. Where Blender has no such editor, JIG follows a program its users already know ([editors/window/editor-types.md](editors/window/editor-types.md)):

**Chat, tasks and automations**

- **Open WebUI** for chat, agents, skills and prompts (skills in the **Agent Skills** format);
- **Claude Code** and **Claude Desktop**, MCP's own clients, for how MCP servers and their tools are used ([ai/mcp/README.md](ai/mcp/README.md));
- **Todoist** and **Linear** for tasks (statuses as Linear and Jira have them);
- **Home Assistant** for automations and dashboards.

**Calendar, contacts and mail**

- **Google Calendar** for the calendar and an event's page;
- **Google Contacts** for the contacts and a contact's page, and for merging duplicates;
- **Thunderbird** for mail, and for how an account's servers are found and a conflict with the server is settled.

**Pages, documents and notes**

- **WordPress** for what a site holds (pages, posts, addresses and visibility), and for its page parents, post types and width previews;
- **Obsidian** for Markdown's three modes (Source, Live Preview and Reading), hidden marks, relative picture paths and the Outline;
- **LibreOffice** for the Spreadsheet editor (Calc's Name Box and cells), and for the ODT documents JIG reads, writes and shows;
- **Hugo** for how a site is made as plain files;
- **Appsmith** for widgets.

**The canvas, tools and the rest**

- **Miro** for the canvas workspace: the notes, texts, pictures and frames follow Miro's board, and so do its panning, zoom, snapping guides and overview;
- **VS Code** for the terminal, and for how release notes are shown;
- **Portainer** for the containers;
- **1Password** for how SSH keys are kept, and **GitHub** for how they are shown.

**ComfyUI**, **Langflow** and **n8n** showed what node workflows can do with models and services. JIG takes ideas from these, not code, and each document says where it follows one and where it departs.

The software JIG is built on, runs and ships is listed with each one's licence in About JIG and the [README](../README.md#acknowledgements). The list comes from one file, `src/lib/app/acknowledgements.ts`, and JIG's website shows it too.

Product names are trademarks of their owners; JIG isn't affiliated with or endorsed by them.

## Open

- JIG is open source, released under the **GNU AGPLv3 or later** ([LICENSE](../LICENSE)), with every feature in it. Nothing is held back behind a paid edition.
- The code and the documents are written for the next developer, human or agent. Each part explains itself, the design is in [`docs/`](README.md) before or with the code, and nothing depends on knowing its history.
