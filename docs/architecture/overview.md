# Architecture overview

> Status: Implemented.

JIG has two parts: the editor, which runs in the browser, and the engine, a Python program that does the work. This page covers what each part does, where each kind of logic lives, and how the repository is laid out.

## Layers

| Layer | Technology | Responsibility |
|---|---|---|
| Editor (frontend) | SvelteKit 3, Svelte 5, Svelte Flow (`@xyflow/svelte`), LIEBARRY design system | The window and its editors: the node editor (graphs, socket widgets, groups, results and previews) and the rest, from Info and the Resource Manager to Chat and dashboards. Editors hold view state and call the engine |
| Engine (backend) | Python, FastAPI, SurrealDB (a server the engine runs) | Node definitions, the type registry, compiling and running workflows, caching, the run queue, every operation on the user's data (workflows, assets and catalogues, files, the database, automations and tasks, agents and chats, dashboards and widgets, packages), settings, the log, and announcing changes |

In production, one engine process serves both the built editor and `/api` on one port ([deployment/running.md](deployment/running.md#deployment)). In development, Vite serves the editor and passes `/api` on to the engine.

## The engine owns node types

The engine is the **source of truth for node types**. The editor has no node types written into it. It fetches the node registry from the engine (`GET /api/nodes`) and draws every node with one generic node component. So adding a normal node needs no work in the editor ([graph/nodes/README.md](../graph/nodes/README.md)).

## Where logic lives

The rule ([PHILOSOPHY.md](../PHILOSOPHY.md#modularity)): **the engine owns data, editors present it.**

| Kind of logic | Lives in | Why |
|---|---|---|
| Anything that reads or changes the user's data: files, workflows, assets, catalogues, settings, runs, the database, automations, tasks, agents, chats, dashboards, widgets | Engine modules, behind `Operations` | One implementation, reachable from the UI, from nodes and by agents ([operations/README.md](operations/README.md)) |
| Validation and compiling | Engine | The rules live in one place. The editor does cheap checks itself (type compatibility while dragging a link) from the type table in `/api/nodes` |
| Editing a workflow document that's open | Editor (`GraphDoc`, `GraphEditor`) | Graph edits are interactive and saved as a whole document. The engine sees the result when it's saved or run |
| View state: selection, zoom, the path into groups, panel sizes, the layout | Editor, saved with the layout | Not user data; never needed by a workflow |

Editing an open workflow's graph is the one kind of data change made in the editor. Those edits aren't operations. Workflows and agents change a workflow by saving its whole document ([ai/building-workflows.md](../ai/building-workflows.md)). Everything else the UI changes goes through an operation. [operations/parity.md](operations/parity.md) lists each with its endpoints and nodes.

## The editor

- **The window** (`src/lib/app/`) is Blender's: workspaces, areas, a header per area, the top bar and its menus, the status bar, and one undo history for the whole window ([editors/window/README.md](../editors/window/README.md)). It knows editor types only through `EDITORS` in `editors.ts`. So a new editor is a component plus an entry there.
- **Editors** each have their own folder: `src/lib/graph/` for the node editor, `src/lib/editors/` for the rest (one folder per type: Info, Preferences, the Resource Manager, File Browser, Text Editor, Spreadsheet, Document Viewer, Terminal, Database, Automations, Tasks, Agents, Prompts, Chat, Dashboard, Layout Editor). State shared between editors (open workflows, the asset library) lives in `.svelte.ts` modules that any editor imports. State for one area lives in the layout (`space()` in `layout.svelte.ts`).
- **The design system** (`src/lib/components/`) provides every control, with `compact` forms for dense UIs.
- **Talking to the engine:** `api()` for requests, and the `/api/events` WebSocket (`engine.svelte.ts`) for the log, the queue and data changes. So every view stays current, whatever made the change ([operations/how-it-works.md](operations/how-it-works.md#keeping-views-current)).

Each folder has a guide, `CLAUDE.md`, with its conventions and traps.

## The engine

`engine/jig/`, grouped here; [engine/CLAUDE.md](../../engine/CLAUDE.md) lists the modules one by one.

| Modules | Hold |
|---|---|
| Graphs and runs | Socket types, the node authoring API and registry, workflow documents and their migrations, the compiler, the executor, the result cache, runs and the queue, `self.ctx`, suggestion sources, bindings |
| `operations/` | Every operation over the user's data, a part per domain joined into one `Operations`, with the parity table ([operations/README.md](operations/README.md)) |
| `app.py`, `api/`, `access.py` | The HTTP app; the endpoints, a module per domain, thin adapters over `Operations` ([api.md](api.md)); which requests are answered ([deployment/access.md](deployment/access.md#access)) |
| Storage and settings | Storage locations, workflow files, the library (assets, catalogues, linked groups), variables and settings, files, the database ([database/README.md](database/README.md)), packages and the default content |
| Features | Automations, tasks, prompts, dashboards, widgets, agents, chats, running programs and terminals, models' providers, the machine's hardware |
| `log.py`, `activity.py` | The log and its files ([logging.md](logging.md)) |
| `nodes/` | Built-in node packs, a subpackage each ([nodes/packs.md](../nodes/packs.md)) |

## Repository layout

```
JIG/
├── src/                     SvelteKit editor (static SPA)
│   ├── lib/app/             The window: workspaces and areas, headers, menus, status bar, undo, engine events
│   ├── lib/graph/           The node editor: its documents, canvas, nodes, sockets, panels, runs
│   │   └── widgets/         Socket widgets that need editor glue (colour, suggestions, tools)
│   ├── lib/editors/         Every other editor type, a folder each
│   ├── lib/components/      LIEBARRY design-system components
│   ├── lib/styles/          Design tokens and styles
│   └── routes/
├── e2e/                     Browser suite (Playwright); its config is playwright.config.ts
├── engine/                  Python engine (uv project)
│   ├── jig/                 The engine (above): operations/, api/, nodes/, defaults/ (shipped content)
│   └── tests/               pytest, a file per area
├── docs/                    These documents (docs/README.md is the map)
├── scripts/                 What the check, testing and releases run (checks, scratch engines, perf, release)
├── Dockerfile               Editor build + engine in one image
└── compose.yaml             Recommended way to run it (volumes, user, localhost-only port)
```

Python tooling: `uv` for environments and dependencies, `pytest` for tests, and `ruff` for linting and formatting. The editor is checked by `svelte-check` and a kept Playwright suite in `e2e/` that drives the whole app against a scratch engine. The development guide is [CLAUDE.md](../../CLAUDE.md), with a guide per part of the code in its folder ([engine/CLAUDE.md](../../engine/CLAUDE.md), [src/CLAUDE.md](../../src/CLAUDE.md) and those under `src/lib/`).
