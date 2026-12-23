# Editor ↔ engine API

> Status: Implemented.

The editor talks to the engine over HTTP and WebSockets. This page lists the endpoints, the events a run streams, and how errors come back. Every endpoint that touches the user's data is a thin adapter over an engine operation ([operations/README.md](operations/README.md)).

The engine is a Python service built with **FastAPI**, with WebSockets for streaming events. In development, Vite passes `/api` on to the engine.

**Headers.** Requests from the editor carry three headers:

- `x-jig-client` names the tab. It goes into the cause of the changes the request makes, so a tab can tell its own changes from others' ([operations/how-it-works.md](operations/how-it-works.md#keeping-views-current)).
- `x-jig-project` and `x-jig-collection` give the window's project and active collection. Runs the request starts run in that project, and what it makes joins it ([library/projects.md](../library/projects.md#runs-carry-their-project)).

**Errors.** Errors from operations are 404 (not found), 400 (invalid), 423 (locked) and 503 (unavailable). The message is in `detail`, and beside it is `message`: the message's id and values, `{id, values}`, which the editor translates ([i18n/engine.md](i18n/engine.md#the-engines-messages)).

**Refusals the editor answers itself** have `detail` as `{message, code}` instead:

- 409 with `taken` and the `path`, when something is already there and Overwrite is off, so the editor can ask to replace it.
- 409 with `unsent` and their count, when an account's calendar or address book has changes its server can't take, so the editor can ask before `discard`.
- 409 with `changed` and the `path`, when a file isn't what the editor last saw (`expect`; an undo writing a file back).
- 409 with `host_key_changed`, when an SSH host offers a different key of a type JIG trusts for it, so Preferences warns of it.
- 409 with `confirm`, when something that can't be undone (removing a volume, a container with its volumes, pruning) was asked without `confirm`, so the editor asks first ([editors/containers/managing.md](../editors/containers/managing.md#asked-first)).
- 400 with `wrong_passphrase`.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Signed out, only `{"ok": true}`; signed in, the status, version and build ([deployment/running.md](deployment/running.md#version)), the storage locations ([deployment/running.md](deployment/running.md#files-and-storage)) and `max_count`, the most runs `POST /api/run` queues |
| `GET /api/nodes` | Node registry: all node descriptors and socket types (colours, conversions) |
| `POST /api/validate` | Compile and validate a workflow without running it: `{ok, issues, nodes}`, each issue `{message, said, severity, group?, node?, path?, socket?}` ([i18n/engine.md](i18n/engine.md#the-engines-messages)), as `/api/run` gives them |
| `POST /api/run` | Compile and queue a run: `{workflow, inputs, viewer?, cache?, move_seeds?, count?, live?}` → `{ok, run, runs, issues, seeds}`; with compile errors nothing runs and `ok` is false. `inputs`: root Group Input values by socket id. `viewer`: an engine path to run up to ([graph/execution/running.md](../graph/execution/running.md#run-to-here)). `cache`: `reuse` or `refresh` for the node editor's runs, else `off` ([graph/execution/caching-and-live-runs.md](../graph/execution/caching-and-live-runs.md#caching)). `move_seeds`: the node editor's, moving the Seed nodes' seeds first, `seeds` their new values (`{group, node, input, value}`) to write back ([nodes/math.md](../nodes/math.md#seed)). `count` (1 to 100): that many runs, `runs` their ids, `run` the first's ([graph/execution/run-queue.md](../graph/execution/run-queue.md)). `live`: an area's id, for its [live run](../graph/execution/caching-and-live-runs.md#live-runs). |
| `POST /api/run` with `key` | `{key, inputs, …}` in place of `workflow`: a saved workflow's group or an asset library's, run as it's saved, its `inputs` by socket name or id ([graph/execution/run-queue.md](../graph/execution/run-queue.md)) |
| `GET / DELETE /api/cache` | Result cache size (entries, bytes, limit; with `?workflow=` also `workflow_entries`, how many that workflow's nodes stored or reused) / forget results: all, `?workflow=`'s, or with `&node=` one node's (an engine path; a group instance's include its nodes), returning `cleared` |
| `GET / DELETE /api/queue` | The queue and recent runs ([graph/execution/run-queue.md](../graph/execution/run-queue.md)), each with its `source`, `class`, `light`, `slot`, and `reason` (with `reason_said`) when it went ahead ([graph/execution/run-queue.md](../graph/execution/run-queue.md#run-priority)) / forget the finished ones |
| `GET / DELETE /api/log` | The Info log ([editors/info.md](../editors/info.md)) / empty Info's view (the log files keep everything) |
| `GET /api/logs` | The log files: `{folder, bytes, files}` ([logging.md](logging.md#log-files)) |
| `GET /api/runs/{id}/activity` | What each node of a recent run did: `{run, nodes: [{node, type, label, inputs, outputs, duration_ms, cached?, side_effects?, error?}]}` ([logging.md](logging.md#in-info)); 404 once the run is too old to be kept |
| `WS /api/events` | The log and queue so far (`hello`), then `log` entries, `log_cleared`, `queue` snapshots and `changed` announcements (`{what, id?, action?, name?, by}`; `what` is `workflow` (`action`: `saved`, `deleted`, `locked`, `unlocked`), `catalogues`, `environment`, `workspaces`, `files` (`paths`: the folders touched and the paths changed), `terminals`, `automations` (`action`: `saved`, `deleted`, `ran`), `database` (`table`, `id` and `action` for a change, neither when JIG's own server finished installing or failed to), `tasks` (`list`; `action`: `saved`, `deleted`, `ran`, or `list` for a list made, renamed or deleted), `calendars`, `calendar_events`, `address_books` or `contacts`; [operations/how-it-works.md](operations/how-it-works.md#keeping-views-current)) as they happen. A log entry with `notify: true` is shown as a toast |
| `WS /api/events`, sent | `{type: "watch", paths}`: the folders and files the window shows, each message in place of the last, watched for changes made outside JIG until the socket closes ([file-watching.md](file-watching.md#whats-watched)) |
| `GET /api/environment` | Environment variables, with where each comes from ([deployment/settings.md](deployment/settings.md#settings)); `?project=<key>` as a project sees them ([library/projects.md](../library/projects.md#settings)) |
| `PUT / DELETE /api/environment/{name}` | Set (`{value}`) / remove a variable; `?project=` the project's |
| `POST /api/environment/{name}/reset` | Back to the system's value; with `?project=`, to Preferences' |
| `GET / PUT /api/layout` | The window layout ([editors/window/README.md](../editors/window/README.md)) |
| `GET /api/system` | Version and build, Python, platform, process, paths |
| `GET /api/system/state` | The machine's state: storage per volume under JIG's folders, CPU use, cores and load, memory, each GPU's use, memory, temperature and driver (or why there's none), and the runtimes' builds ([editors/preferences/models.md](../editors/preferences/models.md#machine)) |
| `GET /api/docs/map`, `GET /api/docs/page`, `GET /api/docs/search` | JIG's own docs: every page in the map's groups / a page or one section, `?path=&heading=&subsections=` / sections found by words, meaning or both, `?query=&by=&limit=&within=&download=` ([editors/docs.md](../editors/docs.md#nodes)). `/api/docs` itself is FastAPI's page of the API, served only while developing (`JIG_DEV_EDITOR`), as it loads Swagger UI from a CDN; its description, `/api/openapi.json`, is always there, signed in, and Redoc isn't served |
| `POST /api/documents/screenplay` | A Fountain text, `{text}`, paged as printed: `{title, pages, count}`, the title page's `centre`, `left` and `right` lines, and each page's `number` and `lines`, each line its pieces `{at, kind, spans, source}` ([editors/text-editor/fountain.md](../editors/text-editor/fountain.md#pages)) |
| `WS /api/runs/{id}` | Replays the run's events so far, then streams live ones until `done` |
| `GET /api/workflows` | Saved workflows: id, name, last updated, `locked`, the root's `usage`, whether it's an `asset`, its `catalogue` and `description`, and for a default `default`: `unchanged` or `changed` ([library/sharing/defaults.md](../library/sharing/defaults.md)) |
| `GET / PUT / DELETE /api/workflows/{id}` | Read (migrated to the current version, [graph/model.md](../graph/model.md#versions-and-migration)), save or delete one workflow document. A locked workflow can't be saved over or deleted: 423 |
| `POST /api/workflows/{id}/lock` | Lock a saved workflow ([graph/model.md](../graph/model.md#locked-workflows)) → `{ok, changed}` |
| `POST /api/workflows/{id}/unlock` | Unlock it: only with the editor's `x-jig-client` header and `{"confirm": true}`, sent after the user confirms ([operations/how-it-works.md](operations/how-it-works.md#the-exceptions)) |
| `POST /api/export` | Export saved workflows and workspaces: `{workflows, workspaces?, include_links?, local?, name?, description?}` → a `jig.package`, or a single workflow document ([library/sharing/README.md](../library/sharing/README.md)) |
| `POST /api/import` | Import a package, workflow or workspace: `{data, conflict}` (`ask`, `keep_both`, `replace`, `skip`) → `{conflicts, workflows, workspaces, skipped}`. With `ask` and ids that are taken, nothing is imported and `conflicts` lists them |
| `GET /api/workspaces`, `GET /api/workspaces/{id}`, `POST /api/workspaces`, `PUT /api/workspaces/{id}`, `PATCH /api/workspaces/{id}`, `DELETE /api/workspaces/{id}` | Workspace templates (shipped, `default: true`) and saved workspaces, each with its `key`; one saved workspace; Save Workspace (`{workspace, id?}`); Update Saved Workspace (`{workspace}`); rename it or change its metadata; delete one ([library/sharing/nodes-and-api.md](../library/sharing/nodes-and-api.md#api)) |
| `GET /api/defaults`, `POST /api/defaults/{id}/restore` | The shipped defaults with their states / revert or restore one (423 if locked) |
| `PATCH /api/workflows/{id}/groups/{group}` | Rename a group of a saved workflow, or change or clear (`null`) its asset metadata, without opening it: `{name?, asset?}`. Renaming the root renames the workflow. |
| `GET /api/assets` | The asset library ([library/assets.md](../library/assets.md)): every asset in the saved workflows (`key`, `type`, name, the workflow it's in, its group id, whether it's the root, its interface, its metadata, and `uses`: the workflows it links, directly or not), and the catalogues |
| `GET /api/resources` | Everything made in JIG, asset or not ([editors/resource-manager.md](../editors/resource-manager.md)): every saved workflow by its root's key (with `usage`, `asset`, `catalogue`, `description`), groups that are assets, agents, skills, prompts and images, each with `type`, `key`, `name`, `catalogue` and `asset`; and the catalogues |
| `GET`, `POST /api/resources/images` | Images kept as resources ([graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)) / import one, cleaned up: `{value, name?, catalogue?, description?}`, a reference or a file's path. `POST …/upload?name=&catalogue=` takes a picture's bytes |
| `PATCH / DELETE /api/resources/images/{id}`, `GET …/{id}/thumbnail` | Change an image's `{name?, description?, catalogue?}` / delete it / its 256-pixel copy for tiles |
| `PUT /api/resources/catalogue` | File a resource in a catalogue, asset or not: `{key, catalogue}` (null for Unassigned). A workflow id, link key, agent, skill or image key ([library/assets.md](../library/assets.md#catalogues)) |
| `POST /api/catalogues` | Add a catalogue with its parents: `{path, unique?, id?}` → `{catalogue, catalogues}`. The path again returns that catalogue, unless `unique`, which picks a free name ("Catalogue.001"). `id` makes it with that id (undoing a delete brings a catalogue back as its assets know it) |
| `PATCH / DELETE /api/catalogues/{id}` | Rename (`{name}`) or move (`{parent}`: a catalogue id, or `null` for the top) a catalogue with what's inside it / delete it and what's inside it. Both → `{catalogues}` |
| `POST /api/links` | Linked definitions from their saved sources ([graph/groups.md](../graph/groups.md#linked-workflows)): `{workflow, keys}` → `{groups, missing, missing_said}`, with the linked groups nested in them; `missing` gives the reason for each key that can't be loaded, `missing_said` its message ([i18n/engine.md](i18n/engine.md#the-engines-messages)) |
| `POST /api/runs/{id}/cancel` | Stop a run, or take it off the queue; `?batch=true`, the runs one Run queued with it too (Cancel All, [graph/execution/run-queue.md](../graph/execution/run-queue.md)) |
| `POST /api/runs/{id}/next` | Run Next: a waiting run goes first, once → `{ok}` |
| `GET / POST /api/automations` | Every automation (with `summary`, its triggers with `text`, `next` and `upcoming` times, `target`: what it runs and its inputs or why it's missing, `next`, `last`, `history`), files that can't be read (`broken`), the system's `timezone` and each trigger kind's event fields (`events`) / create one from a document ([automation/automations.md](../automation/automations.md#shape)); 400 says what's wrong with it |
| `GET / PATCH / DELETE /api/automations/{id}` | One automation / replace the fields given / delete it |
| `POST /api/automations/{id}/run` | Run Now: an interactive run, enabled or not → `{run}`, or `{run: null, error}` |
| `GET / POST /api/tasks` | Every list, the Inbox first, with its tasks in order (`open`, `count`, `statuses`, `own_statuses`, each task's `list`, `status_name`, `category` and `target`: what its workflow runs and its inputs, or why it's missing), files that can't be read (`broken`), the task fields a workflow's inputs can take (`events`) and the default statuses (`default_statuses`) / create a task ([automation/tasks.md](../automation/tasks.md#model)), in `list` (an id or name; the Inbox by default), at the end or `before` a task; 400 says what's wrong. A list of tasks makes them all, in order, so one can go before or under one made before it |
| `PATCH / DELETE /api/tasks` | Many tasks at once, each list written once: a list of changes, each with its task's `id`, made in order → the tasks / a list of ids, deleted with their subtasks → `{ids}`. One refused refuses them all |
| `GET / PATCH / DELETE /api/tasks/{id}` | One task / replace the fields given, a `status` by id, name or category ([automation/tasks.md](../automation/tasks.md#statuses-per-list)), and move it with `list`, `parent` and `before` / delete it and its subtasks → `{ids}` |
| `POST /api/tasks/{id}/run` | Run the workflow that does it, as an interactive run → `{run}`, or `{run: null, error}` |
| `POST /api/task-lists`, `PATCH / DELETE /api/task-lists/{id}` | Create a list (`{name}`, with an `icon` and `icon_colour` if wanted, or a whole list with its tasks, as undo does) / change its `name`, `icon` (an Iconify name), `icon_colour` (`primary`, `accent` or `#rrggbb`), an empty or null icon or colour removing it ([editors/window/forms.md](../editors/window/forms.md#icons)), or `statuses`, its whole set, with `moves` for where a deleted status's tasks go and `task_moves` for some tasks' own, by id ([automation/tasks.md](../automation/tasks.md#statuses-per-list)) / delete it and its tasks; the Inbox can't be deleted |
| `GET /api/database` | Which database (`kind`: `own`, JIG's own server, or `server`, the user's, `location`, `user`), its `status` (`ready`, `busy`, `installing`, `error`, `closed`) and `error`, and the tables of `user` and `system` with their record counts ([database/README.md](database/README.md)) |
| `POST /api/database/retry` | Try Again: install JIG's own server now if it failed a moment ago, rather than after the wait; the database as `GET` gives it |
| `POST /api/database/tables`, `DELETE /api/database/tables/{table}` | Make a table (`{name}`) / delete it and its records → `{count}` |
| `POST /api/database/list` | A page of records: `{table, database, where, order, desc, limit, start, search}` → `{records, total}`. Records are JSON with typed fields named in `$kinds` ([database/records.md](database/records.md#records)) |
| `GET / PATCH / PUT / DELETE /api/database/record?id=` | One record (`&database=system` to read JIG's) / set fields (null removes one) / replace them / delete it, returning it as it was |
| `POST /api/database/records` | Add a record: `{table, data, key}`, or `{id, data}` for an exact id |
| `POST /api/database/search` | `{table, field, query, limit}`: by vector (a list of numbers) or by text → `{results: [{record, distance or score}]}` |
| `POST /api/database/query`, `/execute` | `{query, variables}` → `{statements: [{ok, result, error, time}]}`; Query only reads. SurrealQL that doesn't parse is a 400 |
| `POST /api/database/export`, `/import` | `{path}`: write the user database as SurrealQL → `{path}` / run a file in one transaction → `{statements}` |
| `GET /api/files…`, `PUT /api/files/text`, `PUT /api/files/raw`, `POST /api/files/copy`, `/move`, `/folder`, `/compress`, `/extract`, `/encrypt`, `/decrypt`, `DELETE /api/files` | Browse, read, write, upload, copy, move, delete, compress, extract, encrypt and decrypt files, make folders, and see PDFs' pages ([editors/file-browser/api.md](../editors/file-browser/api.md)) |
| `GET / POST /api/agents`, `GET / PATCH / DELETE /api/agents/{id}` | Agents ([ai/agents/agents.md](../ai/agents/agents.md)): the list (with `default_behaviour`, the behaviour new agents start on, and each behaviour's inputs and hints once in `behaviours`, by key, each agent's `base` only its key) / make one / one, with its workflow's inputs and widget hints (`base`) / change it (`values` merge; null removes one) / delete it |
| `POST /api/tools` | `{tools}` → `{tools: [{key, kind, label, name, description, available, why?, why_said?, side_effects, approval, set, parameters, inputs, size}]}`: what a `tools` value gives a model, for the tool picker |
| `GET /api/agents/{id}/size` | What it sends its model every call before the conversation: characters of its system prompt, tools' schemas and skills' list, and roughly how many tokens ([editors/agents.md](../editors/agents.md#sidebar-n)) |
| `PUT /api/agents/{id}/pictures/{slot}`, `GET /api/agents/{id}/pictures/{name}` | Copy a picture into the agent's folder as its `avatar` or `background` (`{path}`, a file or an image reference; null removes it) / a picture's bytes, cached for good as its name is its content |
| `GET /api/models/connection?model=&kind=` | The connection a model value is on, as a run finds it (`{id, name, kind, label}`), null when none is: what the editor dims the options it doesn't send by ([ai/models/nodes.md](../ai/models/nodes.md#options)), and Model Connection gives |
| `GET /api/models/loaded`, `GET /api/models/info?model=` | The models loaded now, every connection's that loads them or one's (`?connection=`) / one model's details, memory and the context that fits ([ai/models/nodes.md](../ai/models/nodes.md)) |
| `POST /api/models/load`, `POST /api/models/unload` | Load or unload a model (`{model}`), Ollama's or a worker of JIG's own ([ai/models/runtime.md](../ai/models/runtime.md#workers)) |
| `GET /api/targets/{key}` | What a workflow key (`lib:<workflow>:<group>`) or a data source's node (`node:<type>`) runs, without running it: `{key, name, inputs, outputs, usage, hints}`, `hints` each input's widget as it reaches inside (a menu's `options`, suggestions, limits), or why it's missing ([graph/model.md](../graph/model.md#special-nodes)) |
| `POST /api/layouts/{id}/render` | A layout's pages drawn by Chromium to a PDF or a PNG per page, its data sources run first and once per item of `items` for a mail merge (`{path, values, items, format, scale, if_exists}`) → `{paths}` ([editors/layout-editor/running-and-rendering.md](../editors/layout-editor/running-and-rendering.md#rendering)) |
| `GET /api/print` | What the print page draws (`{layout, copies}`: each copy's values, its templates' and what its data sources gave), for the one-time pass Render Layout opened it with |
| `GET /api/runtimes`, `POST /api/runtimes/{runtime}/install`, `POST /api/runtimes/{runtime}/cancel`, `DELETE /api/runtimes/{runtime}` | JIG's own runtime: what's installed and what suits this machine / start installing a build (`{build}`, empty for that one), its progress announced as `runtimes` changes / stop it / remove it ([ai/models/runtime.md](../ai/models/runtime.md#installed-from-preferences)) |
| `GET /api/skills/{id}`, `POST /api/skills`, `PATCH / DELETE /api/skills/{id}` | A skill with its instructions, other files, the agents that use it and its size / make one (`{name, description, instructions}`) / change its front matter or `instructions` / delete it. Skills are listed by `GET /api/assets` |
| `GET /api/prompts/{id}`, `POST /api/prompts`, `PATCH / DELETE /api/prompts/{id}` | A prompt with its template, variables, the workflows that link it and its size / make one (`{name, template, description, variables}`) / change its front matter (name, description, variables, catalogue, tags, author, licence; null removes a field) or `template` / delete it. Prompts are listed by `GET /api/assets`, with their variables and the `interface` their linked group has ([ai/prompts.md](../ai/prompts.md)) |
| `POST /api/prompts/{id}/fill` | `{values}` by variable name → `{text}`: the template filled in, the rest from defaults |
| `GET /api/approvals`, `POST /api/approvals/{id}` | Tool calls waiting for the user / answer one: `{answer: once \| chat \| always \| deny}` ([ai/tools/approving.md](../ai/tools/approving.md)) |
| `GET / POST /api/chats`, `GET / PATCH / DELETE /api/chats/{id}` | Chats ([ai/agents/chats.md](../ai/agents/chats.md)): `?search, pinned, agent, temporary, limit, start` → `{chats, total}` / `{agent, title, temporary}` / one, with `messages_list` (`?limit, before`: the branch shown, each message with its `branch` and any `versions`) and the `turn` running in it / `{title, pinned, temporary: false, agent, folder, branch}` / delete it and its messages, stopping its turn |
| `GET /api/chats/{id}/markdown` | The whole chat as Markdown, as Export as Markdown writes it and Get Chat outputs it → `{text}` |
| `GET / POST /api/chat-folders`, `PATCH / DELETE /api/chat-folders/{id}` | Chat folders ([editors/chat/chats-list.md](../editors/chat/chats-list.md)): `{folders}` / `{name, parent, id?}` (`id` brings a deleted one back, for undo) / `{name, parent}` (a folder can't go inside itself) / delete it, moving what it held to its parent → the folder with the ids that moved, `{chats, folders}` |
| `POST /api/chats/{id}/send`, `/regenerate`, `/stop`, `/messages` | Send a message (`{text, edit?}`, an edit a new version on a branch) → `{run, reply_node, message, chat}`; answer the last message again, on a branch; stop the turn; add a message without a turn (`{role, content}`) |
| `POST /api/chats/{id}/widgets` | Show a widget in the chat, a message of its own (`{widget}`, a saved one's key, or `{layout}`, a layout document, with `params`, [editors/chat/widgets.md](../editors/chat/widgets.md)) → `{chat, widget, message}` |
| `POST /api/chats/{id}/messages/{message}/widgets/{widget}/sources/{source}/run` | Run a data source of a widget the message shows, only what it names (`{inputs, manual, secret, path}`, as a placement's, and `asked`, the user's Run of what waited) → `{run}`; a run an agent couldn't make unasked, by itself or pressed → `{run: null, waits}`, the workflow's name (chat.md#what-a-widget-runs) |
| `POST /api/chats/{id}/messages/{message}/widgets/{widget}/answer` | Answer a widget the message shows with one of its events (`{event, values, controls, edit}`): sent as the user's next message, its outputs' values as JSON, the controls' kept with it → what Send gives (chat.md#answering) |
| `POST /api/chats/{id}/messages/{message}/widgets/{widget}/keep` | Keep as Widget: a widget an agent made for the chat made a layout of the user's, in the chat's project, the message naming its key as `kept` beside its own copy ([editors/chat/widgets.md](../editors/chat/widgets.md#keeping-one)) → the layout, as Get Layout gives it, and `made`; one kept already, and still there, again, `made` false |
| `GET /api/suggest/{source}` | Suggested values for an input ([graph/nodes/input-widgets.md](../graph/nodes/input-widgets.md#suggested-values)): `{items: [{value, label, detail?, group?, label_said?, detail_said?, group_said?, node?}], error?, error_said?}`, a `_said` beside a field in the engine's words, and `node` when the label and detail are the nodes' own text |

## Run events

A queued run sends nothing until it starts. Then it sends these events, in this order:

1. `run_started`: the required set, in run order.
2. For each node: `node_started`; any `node_stream` (`text` to append), `node_progress` (`fraction`, `message`, and `said` when it's the engine's words) and `node_log` (`level`, `message`); then `node_finished` (with `duration_ms`, and `cached: true` when the result was reused) or `node_error` (a [live run](../graph/execution/caching-and-live-runs.md#live-runs)'s `node_held`).
3. `preview`, as soon as the observed node finishes.
4. `nodes_skipped`: `nodes` are required nodes that [lazy inputs](../graph/execution/running.md#lazy-inputs) left out. It's sent once nothing left to run can pull them, one per round of decisions, so a run may send several. `through` lists the reroutes and Previews their values would have passed through, and the outputs of group instances and muted nodes as `path:output`. A tool run inside sends its own, named under the node that called it.
5. `result`: the root Group Output's values. A viewer run doesn't send it.
6. Finally `done`: `succeeded`, `failed`, `cancelled` or `held`.

A failed node's `node_error`, and a failed run's `error` in `done`, have its `node`, its `message`, and `said`: the message's id and values, and a failed pass's `passes`, which the editor translates ([i18n/engine.md](i18n/engine.md#the-engines-messages)).

A zone ([zones/inspecting-and-editing.md](../graph/zones/inspecting-and-editing.md#events-and-progress)) sends `zone_pass` (`node`, `pass`, `passes`, `message`, `said`) as each pass starts. Its body's nodes send their events with `pass`, but only for the inspected pass and for a pass that fails.

Every event has a `seq` number. Node ids in events are flattened paths ([graph/execution/running.md](../graph/execution/running.md#pipeline)). The editor shows a nested node's status on the outermost group instance that contains it.

Values in events must be JSON-safe. Non-finite floats, integers too large for JavaScript, and unknown objects are sent as text. Very long text is truncated.

## Validation

Validation runs in the engine, not the editor, so the rules live in one place. The editor does cheap checks itself (such as type compatibility while dragging a link) using the type table from `/api/nodes`.

## Planned

- Endpoints for each planned feature are listed in its document.
