# Roadmap

> Status: **Living**. What's done, the order for what comes next, and smaller items waiting for a home. The order is a proposal; each version is planned in detail when it starts.

## Done

JIG was first built as a run of milestones, each done when what it lists worked.

| Milestone | Done when |
|---|---|
| **Foundations** ✅ | The engine skeleton serves `/api/nodes`. The editor draws nodes generically from descriptors, with socket widgets, type colours, and hiding unused sockets and collapsing nodes. The editor is a static SPA build. |
| **Evaluation** ✅ | The graph document model (save and load) works, and Group Output and Group Input exist. The engine flattens, prunes, validates and executes graphs. Results and observer previews are streamed back. |
| **Groups** ✅ | Definitions and instances, nesting to any depth, Ctrl+G, ungroup, Tab to enter a group, Make Unique, user counts, and interface editing. |
| **Core and Ollama nodes** ✅ | Item lists, run context with streaming, and suggested values. Text, conversion, JSON, file and more math nodes. Prompt templating (Format String). Ollama Chat and Message nodes with live streamed output. |
| **Quality of life** ✅ | Caching (so changing a downstream node doesn't rerun an LLM), mute (Blender's mute is also its bypass), reroutes and frames, node labels, "evaluate up to here" through the viewer, and Input/Output naming at the top level. |
| **Workspaces and editors** ✅ | The Blender-style window: workspace tabs, areas that split and join, an editor type per area, a status bar with run progress, and a run queue. The node editor becomes one editor type with a header, toolbar (T) and sidebar (N), and several can show different workflows. Info and Preferences are the first other editors. |
| **Assets and linked workflows** ✅ | Workflows and groups can be marked as assets, with metadata and catalogues, and browsed in the Asset Browser. Assets from other saved workflows are added as linked, read-only instances that follow their source, can be made local, and survive a missing source. Interface sockets have descriptions. |
| **Operations and parity** ✅ | Every data capability of the UI is an engine operation (`operations.py`), reached from the API and from nodes. Each records its cause and announces its change, so editors refresh whoever made it. Catalogue editing moved from the editor to the engine. Nodes for workflows, assets and catalogues, environment variables, the log, runs, the cache and Ollama models, with `side_effects` and `secret` sockets. A parity table and a test keep every endpoint covered. Every run and node is recorded with its inputs and outputs, shown in Info and written to rotated log files. |
| **Undo, sharing and defaults** ✅ | Global undo and redo for workflow edits and catalogue and asset operations, with the Edit menu's Undo History ([editors/window/saving-and-undo.md](editors/window/saving-and-undo.md#undo)). Locked workflows that only the user can unlock ([graph/model.md](graph/model.md#locked-workflows)). Multi-input sockets drawn as Blender's pill, with Join Strings as the first document migration ([graph/nodes/special-sockets.md](graph/nodes/special-sockets.md#multi-input-sockets), [graph/model.md](graph/model.md#versions-and-migration)). Import and export as JSON packages, a File menu, and default workflows, catalogues and workspace templates seeded on first start and kept up to date, with Revert to Default and Restore Defaults ([library/sharing/README.md](library/sharing/README.md)). |
| **Files** ✅ | The File Browser (places, bookmarks, copy, move, rename, delete, upload, drag onto a node editor) and the Text Editor on a CodeEditor component, over a shared `files.py` with operations, endpoints and nodes: Load Folder (filtered by kind, type and hidden files, recursive), Load File (any file; contents read only when used, through on-demand outputs), File Info, Save Text, Save JSON, Copy, Move, Delete File and Make Folder. Match Regex, Filter by Regex, and Regex on Replace String. Workflow version 3 turns Read Text File into Load File ([editors/file-browser/README.md](editors/file-browser/README.md), [editors/text-editor/README.md](editors/text-editor/README.md), [graph/nodes/special-sockets.md](graph/nodes/special-sockets.md#on-demand-outputs)). |
| **Editor polish** ✅ | Node header icons and colours, group instances drawn as a stack, cache marks and **Run to Here** ([graph/execution/running.md](graph/execution/running.md#run-to-here)). Right-click menus everywhere ([editors/window/commands.md](editors/window/commands.md#context-menus)). Copy, paste, duplicate, rename, swap, delete with reconnect, inserting onto a link, grid and snapping ([editors/node-editor/editing.md](editors/node-editor/editing.md#editing)). Compact multi-input sockets and Special Character. Unsaved marks on workspace tabs. Themes, palettes and background effects ([editors/preferences/themes.md](editors/preferences/themes.md)). Info counts as badges. Import and export through a file dialog ([editors/file-browser/file-dialog.md](editors/file-browser/file-dialog.md)). |
| **Terminal** ✅ | The Terminal editor: shells in the engine on pseudo-terminals, kept across reloads and shared by areas, with Open Terminal Here in the File Browser; off when the engine listens beyond this machine. The engine answers only to names it knows and takes changes only from its own pages ([architecture/deployment/access.md](architecture/deployment/access.md#access)). Run Command over the same `process.py`, streaming its output, with secret environment items, a timeout, and Sudo through an askpass helper ([editors/terminal.md](editors/terminal.md)). |

With these, JIG was a working MVP: workflows could be built, run, grouped, reused and organized. What followed was refinement and new features.

## After the MVP

These were done in this order, foundations first, so later features were built on them instead of each inventing its own: operations before the editors that need them, triggers before automations and widgets, and tools (files, commands, tasks, the database) before the agents that use them.

| Milestone | Contents |
|---|---|
| **Triggers and automations** ✅ | Run sources, shown in the queue and Info. Run priority, interactive before background, with its policy in Preferences ([graph/execution/run-queue.md](graph/execution/run-queue.md#run-priority)). `slow` nodes, and the Run Workflow node. Automations: a workflow asset run by schedules (once, every interval, on days and times, or by cron) or at start-up, with missed schedules, overlap, failure toasts and recent runs. Their nodes, and the Automations editor ([automation/triggers.md](automation/triggers.md), [automation/automations.md](automation/automations.md), [editors/automations.md](editors/automations.md)). |
| **Tasks** ✅ | Task lists (one file each, the Inbox always there). Tasks with status, assignee, subtasks to any depth, due dates, priority, tags, links, and a history of who changed what. A workflow asset with inputs that does the task (its Run button, with the task as the run's source). Their nodes, and the Tasks editor: lists, a list view grouped by status and a board, a filter, drag to reorder, nest and move, and the sidebar ([automation/tasks.md](automation/tasks.md), [editors/tasks.md](editors/tasks.md)). |
| **Caching for building** ✅ | Only the node editor's runs use the result cache (reuse, or Run Fresh); every other run runs fresh. Reused nodes no longer flash as running. The Cache menu, with Reuse Cached Results per area and clearing a workflow's results or all; Clear Cached Result on a node; and the Clear Cache node by workflow and node ([graph/execution/caching-and-live-runs.md](graph/execution/caching-and-live-runs.md#caching)). |
| **Database** ✅ | SurrealDB embedded in the engine, or a server set in Preferences › Database. A `system` database for JIG's own tables and a `user` database for the user's, kept apart by the database's own roles. The operations and their nodes: tables, records, search by vector and full text, read-only Query, Execute, and export and import as `.surql`. The Embed node, and the Database editor, after Blender's Spreadsheet ([architecture/database/README.md](architecture/database/README.md), [editors/database.md](editors/database.md)). Also: event sockets end when the engine stops. |
| **Chat and agents** ✅ | Behaviours (Agent Input and Agent Output), the `tools` and `skills` types, and the Agent node's tool loop. Nodes, workflows and agents as tools, and approvals of side effects. Agent and skill assets. Chats in the database, with temporary chats, and the Chats and Chat editors. The chat, agent and skill nodes. Agents as automation targets and task assignees. The default Behaviour, Remember and Recall, Assistant and Chat workspace ([ai/agents/README.md](ai/agents/README.md), [editors/chat/README.md](editors/chat/README.md)). Also: Make Object, Current Time, more Switch types, and a fix for hourly intervals across a clock change. |
| **Agent UX** ✅ | Header browsers with Recent and All, and the Asset Browser becoming the **Resource Manager**, listing everything with a catalogue tree per kind ([editors/resource-manager.md](editors/resource-manager.md)). The **Agents** and **Skills** editors, with avatars, backgrounds, a loaded-model dot, and a sidebar of what an agent costs to run ([editors/agents.md](editors/agents.md), [editors/skills.md](editors/skills.md)). **Chats** with pinned chats and agents, nested folders and Recent by day, and **Chat** with a raised composer and each turn's thinking and tool calls in the sidebar ([editors/chat/README.md](editors/chat/README.md)). Agent workflows renamed **behaviours** throughout ([ai/agents/behaviours.md](ai/agents/behaviours.md)). |
| **Prompts** ✅ | Prompt assets as Markdown files, linked into workflows like groups ([ai/prompts.md](ai/prompts.md)): the asset kind, its operations and nodes, and linking prompts in the node editor; the Prompts editor, and prompts in the Resource Manager; and `/` in the chat composer, with a small form for a prompt's variables. Also **Notifications**, a pop-up from the status bar with agents' questions, the run in progress, the queue and recent toasts ([editors/window/status-bar.md](editors/window/status-bar.md#system-notifications)). |
| **Widgets and dashboards** ✅ | **Opening editors** in place, in a pop-up window or by asking, with Back, and every editor's toolbar and sidebar drawn by the window ([editors/window/editor-types.md](editors/window/editor-types.md#opening-editors)). **Dashboards** and **Home**, and headers that hide, flip or fold their menus ([editors/dashboard/README.md](editors/dashboard/README.md)). **Area widgets**, and **widgets** built in the basic Widget Editor (now the Layout Editor) and placed with their own parameters ([editors/layout-editor/README.md](editors/layout-editor/README.md)); the Widget editor type, and Delete Everything ([library/sharing/defaults.md](library/sharing/defaults.md#delete-everything)). The **default Home** ([editors/dashboard/home.md](editors/dashboard/home.md#the-default-home)). |
| **Backups and sharing** ✅ | Packages carry every kind, with pictures and skills' files inside, following what each thing uses by key. **Export Backup…** (everything, with chats, the database and the layout optional) and **Share Assets…** (documented assets only, with a name and description). Every import shows what the file holds first, with its **fingerprint** and what's here already, and Keep Both rewrites references to new ids. Export Backup, Share Assets and Inspect Package nodes ([library/sharing/exporting.md](library/sharing/exporting.md#backups-and-shared-packages)). Also: dialogs keep their title and buttons in view while they scroll. |

## Toward v0.1

After backups and sharing came a review of everything built, of the vision, the development notes, and the notes and ideas kept since. The work to v0.1 was planned in six phases, all done. v0.1 is released to testers. Three things were held for later: taking the testers' feedback widgets and defaults out before a release, since done for the public release, the move to SurrealDB 3, and stopping the database's server with a killed engine on macOS and Windows. The golden paths were held for the launch's preparation.

| Phase | Contents |
|---|---|
| 1. Housekeeping ✅ | The rename to **JIG**, CLAUDE.md split by folder, tests by feature, a kept browser suite, docs cleanup, `operations.py` and `app.py` split, a performance pass, and type-checking the engine. |
| 2. Bugs ✅ | The review's bugs, and a behaviour's own Group Output beside its Agent Output. |
| 3. Shared fixes ✅ | Saving made consistent, backgrounds and effects in every editor, form layout, prompts and skills by ID, folders, window chrome, and file pickers. |
| 4. Editor tweaks ✅ | Per editor, from the review. |
| 5. Node library ✅ | Vectors, math, switches, lists, JSON, CSV, date and time, files, the web, Git, FFmpeg, and a Python Script node. |
| 6. v0.1 features ✅ | Loops, models across providers with image generation's foundation, the context pipeline, sign-in, safe sharing, and the database as a server JIG runs; i18n as a stretch. |

## After v0.1

Each version after v0.1 has a theme and is planned in a phase of its own. The next one is planned in detail; the rest are themes with their contents until it's their turn. Launch, when JIG goes public, is v0.8, on 23 December 2026.

| Version | Theme | Contents |
|---|---|---|
| v0.2 ✅ | **Projects, time and mail** | Projects as a scope over what exists; statuses per list; a calendar of everything dated, with CalDAV, and contacts with CardDAV, each event and contact with a page of its own; Outlook's through Microsoft Graph; email over IMAP and JMAP with a new-mail trigger; file watching and file triggers; and JIG native on macOS and Windows. Also a system tray, What's New, right-to-left layout and Move to New Workflow. |
| v0.3 ✅ | **The canvas** | Canvas workspaces, an infinite desktop of working editors and widgets; notes on the surface; dashboard apps; workflows that drive the window; the Widget editor made the Layout editor, with nested widgets; widgets in chat; the command palette; and more background effects. |
| v0.4 ✅ | **Documents and data** | Documents and PDF, spreadsheets, charts, presentations and fixed layouts, Fountain, the database as a graph, state kept between runs, a theme editor, a docs viewer and a document viewer, and workflows that build workflows. |
| v0.4a ✅ | **Public pages** | Pages published from the Layout editor by a public server of their own, forms visitors submit, and a Sites editor of every page and post. |
| v0.5 ✅ | **Media** | The Image Viewer and editing; video (player, sequencer, timeline); audio and voice input; 3D authoring (a viewer, light geometry nodes, MaterialX and OpenPBR materials); MCP servers both ways; and models of every kind, and from Git LFS. |
| v0.6 ✅ | **The system** | SSH keys, containers, node packs from outside and signed, sounds, phones and a full-screen view, canvases and workspaces as assets, and pies. |
| v0.7 ✅ | **Impact** | What the developer's review of the app finds that's cheap, seen and worth having at launch; and Node in the image, for `npx`'s MCP servers. |
| v0.8 ✅ | **Launch** | JIG public on 23 December 2026: docs and credits, defaults, videos, a red team, the licence, GitHub and Docker Hub, and a website. |
| v0.9 | **After launch** | People's reports first; then what the launch found (a Play Media node, optional inputs for tools, forms' results kept, automations in packages), speed with big graphs and long lists, a trash for files, the spreadsheet's sort and filter, sites in several languages, and several JIGs linked, so one runs what needs another's hardware. |
| v0.10 | **Further** | Linux programs and a web viewer in an area, torrents, a package's own Python environment, video editing made robust, and then each domain gone over in depth. |

### Coverage

The domains a workbench should reach, and how far each version takes them:

| Domain | v0.1 | Later |
|---|---|---|
| Documents and PDF | Text, Markdown, web pages read | v0.4: documents and PDF |
| Data and spreadsheets | CSV, JSON, the database | v0.4: spreadsheets, the database as a graph |
| Presentations | | v0.4: presentations, the Layout editor |
| Images | The `image` type, previews, generation's foundation | v0.5: the Image Viewer and editing |
| Video | FFmpeg nodes | v0.5: player, sequencer |
| Animation | | v0.5: timeline, Blender |
| Communication | Chat, agents, HTTP | v0.2: email, calendars, contacts |
| Automation and scripting | Automations, Run Command, Python Script, loops | v0.2: mail, event and file triggers; v0.4: state between runs |
| A development environment | Terminal, Text Editor, Git | v0.6: containers, SSH keys; v0.9: Linux programs |
| Data visualization | Tables in the Database editor | v0.4: charts, the graph view |
| Files and archives | File Browser, file and archive nodes | v0.2: watching, projects |

## Smaller items

Things that don't need a version of their own, to pick up alongside others:

- A warning when a workflow has no Group Output.
- Hide socket values ([graph/model.md](graph/model.md#node-display)).
- Catalogues nested more than one level in the Add menu.
- An editable keymap.
- Keeping a widget control's value across reloads, as an option on the control ([editors/layout-editor/README.md](editors/layout-editor/README.md#open-questions)).
- Showing whether a workflow asset is ready to be a tool ([editors/resource-manager.md](editors/resource-manager.md#planned)).
