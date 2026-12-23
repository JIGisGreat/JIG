# Projects and collections

> Status: **Implemented**: projects and collections in the engine, their pointers kept true, the API and the nodes (`projects/`, `operations/projects.py`, `nodes/library/projects.py`); runs carrying their project, and what's made joining it; a project's settings, read per run, and Preferences' scope switch; the window in a project, its lists scoped; and collections in several places, in the Resource Manager, the active collection, and adding to them (`app/collections.svelte.ts`).

A project scopes what's in front of the user to the work at hand, and can set its own keys and defaults. It points to what exists rather than holding copies, as Blender's scenes and collections link objects rather than own them. Collections group items inside a project, as Premiere Pro's bins do. A workspace is not a project ([editors/window/workspaces.md](../editors/window/workspaces.md#workspaces)).

## What a project is

A project is a name, a list of **pointers**, and its own [settings](#settings). Projects are written by hand, so they're files ([architecture/database/server.md](../architecture/database/server.md#why-a-database)): `data/projects/<id>.json`, key `project:<id>`.

- **A pointer is a resource's key or a file's path.**
  - A key is any resource's, opaque as everywhere else: `agent:<id>`, a workflow's link key, `chat:<id>`, `automation:<id>`, `task_list:<id>`, `task:<id>`. So a new kind can belong to projects without the project knowing it.
  - A path is to a file or a folder, kept absolute. A folder's pointer takes in everything inside it.
- **Anything can be in several projects**, as an object can be in several of Blender's scenes. Removing it from a project, or deleting the project, never deletes it.
- **Deleting a thing removes its pointers.** The engine does it where the thing is deleted, so a project never lists what's gone: a workflow takes all its link keys, a task list its tasks', and a folder deleted in JIG everything inside it.
- **A file moved or renamed** has its pointers follow it. That's so in JIG (the File Browser, the file nodes), and outside it too, as the folders projects' files are in are watched ([architecture/file-watching.md](../architecture/file-watching.md#how)). A file moved where nothing watches, or deleted outside JIG, shows as missing, with Remove, and is found again if it comes back.

## Being in a project

The user works outside any project, seeing everything as JIG shows it now, or loads one from the **project selector**. It's at the right of the top bar, where Blender has its scene selector (`app/ProjectSelector.svelte`): a data-block selector framed as one group, *No Project* outside one.

- **Where it sits:** it starts folded into a folder icon among [the tray's](../editors/window/tray.md), opening in a pop-out. Its pin keeps it open in the bar until it's pinned off again (`project_open`). The status bar names the window's project either way ([window/status-bar.md](../editors/window/status-bar.md)).
- **Its browser** ([editors/window/area-header.md](../editors/window/area-header.md#browsers)) has New Project, *No Project*, and the projects by name. A project's right-click offers Rename and Delete Project. Deleting is an undo step that makes the project again with its pointers, not its settings.
- **In the selector:** its name is renamed in place, **New** makes a project and puts the window in it, its name selected to type over, and **×** leaves it. A new project named as another is numbered, as Blender numbers names (*Project.001*); a collection is numbered only among collections.

What being in a project changes:

- **Each browser window has its own**, as each of Blender's windows has its scene, so two windows can be in different projects. It's kept for the tab (`sessionStorage`), through a reload, and a new window starts in the last one chosen (`localStorage`). The window's requests carry it in `x-jig-project` (`app/project.svelte.ts` puts it into `clientHeaders`).
- **Lists show the project's items**, their search and counts too:
  - the Resource Manager;
  - Chats (the list and the Chat editor's);
  - Tasks (the lists it has whole, and of the others the tasks it has; the Inbox always);
  - Automations;
  - Sites (its header's browser, and the site it shows first; a site shown from elsewhere turns All Projects on);
  - and the Agents, Skills and Prompts lists.

  A workflow is in the project by any of its link keys. **All Projects** shows everything, as the Outliner's Blender File view does, so nothing outside the project is out of reach. It's a switch in each list's filters (`ProjectFilter.svelte`), and in the Agents, Skills and Prompts lists' right-click, kept per area.
- **Browsers list everything:** an editor's data-block browser (Open, the dashboards', widgets' and texts'), and the node editor's Add menu and pickers. The Sites editor's is the one exception, as it's the only list of sites there is. That's as Blender's ID browsers list every data-block in the file, whatever the scene.
- **The File Browser** offers the project's folders and files first, as bookmarks under its name, and still goes anywhere ([editors/file-browser/README.md](../editors/file-browser/README.md)).
- **What the user makes joins the project**, and its [active collection](#collections) if one is chosen, as a new object joins Blender's active collection. So does what's made by a run in the project.

## Runs carry their project

Every run records the project it belongs to, and the collection what it makes joins. That's its **place**, `{"project", "collection"}` as keys, either left out, kept in the queue's summary of the run and its activity record. The [settings](#settings) it reads, and what it makes, follow from that.

- **A run started by hand** belongs to the window's project and active collection. The editor's requests carry them in `x-jig-project` and `x-jig-collection` headers, beside `x-jig-client` ([architecture/api.md](../architecture/api.md)). A dashboard's workflow form runs in the window's too.
- **A run inside a run** (a tool call, Run Workflow, Send to Agent without a chat) belongs to its parent's.
- **What starts runs by itself** names the project its runs belong to, in its `project` (a project's key, or null): an **automation**, a **chat** (its turns) and a **widget** (its data sources).
  - It's the window's when it's made.
  - Update Automation, Update Chat and Update Layout change it, and so does **Runs In** in their sidebars (`app/ProjectField.svelte`): an automation's Runs, a chat's Project and a widget's Data.
  - Being in a project and running in one are kept apart, so something listed in two projects still runs in one.
  - A task's run is in the project of whoever started it.
- **A place is read as it is when the run starts.** A project that's gone, or a collection that isn't in the project named, is left out. So deleting a project leaves what named it running in none.
- **Nothing in a workflow is about projects.** A workflow asks for an environment variable with Get Environment Variable, or a model with its connection, and is given the run's project's value. The same workflow in two projects uses two keys without knowing it. The project nodes that take a project use the run's when theirs is empty.

**What's made joins the place.** The engine does it where each thing is made (`_join_made`), as deleting removes pointers where things are deleted. What joins:

- a new workflow (its root's link key), agent, prompt, skill, dashboard, widget, image resource, automation, task list, task and chat (a temporary one once it's kept; an automation's agent reply in its run's);
- a file or folder written, copied, downloaded, extracted, exported or cloned. A file joins as the topmost folder the write made, below the files folder. It doesn't join at all when it was there already, or is inside a folder the project has. A moved file isn't made.

Undoing a delete makes the thing again, so it joins the window's place.

## Settings

A project overrides what the engine keeps in `settings.json`, as VS Code's workspace settings override the user's. The overrides are in its record's `settings`:

- **Environment variables**, each a value, or null for one the project unsets whatever Preferences says.
  - Secrets are sealed with the account's data key, as Preferences' are, under the project's id and the name, so a value can't be moved to another project ([architecture/sign-in/secrets.md](../architecture/sign-in/secrets.md#secrets)). A new recovery key seals them again, and `jig reset-password` without one removes them.
  - Model services' keys are variables ([ai/models/connections.md](../ai/models/connections.md)), so a project uses its own keys this way. Ollama's address is `OLLAMA_HOST`.
- **Default models**, of each kind. A kind it doesn't set is Preferences'.

The order is the project's, then Preferences', then the system's.

**What's the engine's alone isn't a project's** (`engine_only`):

- where it listens and keeps its files, the queue, the database, how models load on this machine, Keep Old Branches, and `TZ`, which schedules read;
- every `JIG_*` name but those a run reads. Those a run reads are Tool Approval and its wait (`JIG_TOOL_APPROVAL`, `JIG_APPROVAL_TIMEOUT`, [ai/tools/README.md](../ai/tools/README.md)), the asset defaults (`JIG_ASSET_*`), Web Search's provider (`JIG_SEARCH_PROVIDER`, `JIG_SEARXNG_URL`, `JIG_TAVILY_API_KEY`) and `JIG_OLLAMA_LOCAL`.

Connections, JIG's runtimes and its models are the same in every project. The interface, the theme and the layout are the user's.

**Resolved per run, never in the process.** Preferences' variables are the engine's own environment ([architecture/deployment/settings.md](../architecture/deployment/settings.md#settings)). But runs in two projects can run at once, so a project's are never put there.

- **A run sets its project as it starts**, and a request its window's.
- **Every setting is read through `Operations.environ()` and `settings()`**, which lay the project's over Preferences'. That covers Get Environment Variable, the AI nodes' connections and keys, the default models, Tool Approval, Web Search, and the programs a node starts (Run Command, Python Script, Git, FFmpeg), in their environment, given JIG's `ssh-agent`'s socket over it ([architecture/ssh-keys/agent.md](../architecture/ssh-keys/agent.md#what-uses-them)).
- **A project's secret that's still locked** is left out, never replaced by Preferences'.
- **Reading a project's settings** costs a check of its file's time: they're kept opened until it changes.
- **A test guards it:** `test_nothing_reads_a_setting_from_the_process` fails for an operation or node that reads the process's environment instead.

**Nodes change their project's.** In a project, Set, Remove and Reset Environment Variable change the project's variable and leave Preferences' (Reset uses Preferences' again), and Set Default Model the project's default. They refuse `JIG_*` names as they do outside one, so an agent can't set its project's approvals to *Never Ask*, and the names that change what programs load or where they connect ([architecture/deployment/settings.md](../architecture/deployment/settings.md#from-a-workflow)). List Environment Variables and Default Models show what the run's project sees.

**In Preferences**, a **Settings For** switch sits above Environment and AI, as VS Code's *User* and *Workspace* tabs do.

- **All Projects** edits Preferences as before, and a project edits its overrides. Those pages start on the window's project, or All Projects outside one, and leaving them goes back to All Projects.
- **Environment** then lists the project's own variables (source *Project*, with **Use Preferences'**). Show All lists the rest, their values Preferences'. It leaves out the engine's alone.
- **AI** shows only Default Models, Agents' approvals and Web Search, each one the project sets marked with Use Preferences'.
- **The endpoints** take `?project=<key>`: `/api/environment` and its changes, `/api/models/defaults`, and `/api/connections` for whether each key is set there.
- **A project's record** lists the variables it sets and its default models under `settings`, never their values.

## Collections

Collections group anything in a project by hand: a project's research, the drafts for one client, the workflows of one pipeline. They're Blender's collections, and work as Premiere Pro's bins do.

- **The same record and code as a project**, with `type: collection`, key `collection:<id>`, and its `parents`, projects and other collections, so they nest. They have pointers and no settings.
  - A collection in none is in no project.
  - When no project is loaded, every collection is shown, each project's under it.
  - An older record written with one `parent` is read as `parents`.
- **A collection can be in several projects and collections**, as one of Blender's collections can be linked into several scenes. Its `projects` are those at the top of its parents.
  - The cycle check walks every parent, with explicit stacks (`records.py`).
  - Deleting a project or a collection unlinks the collections inside it. It deletes only those it was the last parent of, and theirs in turn, never what they point to. The endpoint returns what it deleted and unlinked, so the editor's undo makes them again and links them back.
- **An item can be in several,** as an object can be in several of Blender's collections. A collection's pointers are kept within each of its projects', so:
  - adding something to a collection adds it to every project it's in;
  - a collection linked into a project brings what's in it;
  - removing something from a project removes it from every collection in it, one linked elsewhere too.
- **The active collection** is the window's, as its project is (kept for the tab, `x-jig-collection`). It's chosen by clicking one in the Resource Manager. What's made in the window joins it, and so every project it's in. Leaving the project, or the collection leaving it, makes none active.
- **They're listed in the Resource Manager**, above its catalogues, with their items, files among them, and made, linked, moved and deleted there ([editors/resource-manager.md](../editors/resource-manager.md#collections)). Resources and files are added with **Add to** in a right-click, there, in the File Browser and in every list of things a project holds (agents, skills, prompts, chats, tasks, task lists, automations), or dragged onto one.

**Catalogues stay.** A catalogue files each resource once, for the whole library, so it can be found and offered. A collection is a working group inside a project, of anything, files too, with an item in several. Whether catalogues and chat folders become collections later is an [open question](#open-questions).

## Operations and nodes

The logic is the engine's (`engine/jig/projects/`, `operations/projects.py`), with `/api/projects` and nodes over it in the Library's Projects menu ([architecture/operations/README.md](../architecture/operations/README.md)):

- **Create Project**, **Update Project** and **Delete Project**; **List Projects** and **Get Project**.
  - Update Project sets the name, and a collection's parents, which links it into several. A project's settings go through the variable and default model nodes ([above](#settings)).
  - A Kind menu on Create and List takes *Collection*, with a Parent (on List: those directly in it). So collections need no nodes of their own, and every node takes a project's key or a collection's.
- **Add to Project** and **Remove from Project**, of resources' keys and paths, as lists, text with one per line, or List Project Items' output. A path added must be there.
- **List Project Items** gives each item's key or path, kind and name, and whether a file is missing (one gone is taken for a folder when its name has no extension), filtered by kind. `?kind=files` gives files and folders alone, without reading every resource for its name.
- **The run's project:** Get Project, Add to Project, Remove from Project and List Project Items take the run's project when theirs is empty ([Runs carry their project](#runs-carry-their-project)).
- **Endpoints:** `GET` and `POST /api/projects` (`?kind=collection&parent=<key>` lists collections); `GET`, `PATCH` and `DELETE /api/projects/{id}` (a delete gives what it `deleted` and `unlinked`); `GET` and `POST /api/projects/{id}/items` (a file there with its `mime`, `size` and `modified`, for its thumbnail); and `POST /api/projects/{id}/items/remove`.
- **Changes are `projects` change events**, with the record's key, so every window's lists follow them. It's `action: items` when only what it points to changed, which Preferences passes over. A window reads the lists once more after a burst of them (a run making many things), not once each.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Name | Scene | Project | A scene is a 3D word; JIG's is a body of work |
| What's in one | Objects, through collections | Resources and files by pointer, a folder with what's inside it | JIG's things are files and resources, not objects in one file |
| Deleting one | Data no longer used is purged when the file is saved | Never deletes what it pointed to | A project is a view of the user's work, not its owner |
| Settings | The scene's own (units, render settings), apart from the preferences | Overrides of Preferences' variables and AI settings, as VS Code's workspace settings | So a project changes keys and defaults without the user copying the rest |
| Collections | Hold objects, and the scene's view layers show or hide them | Hold resources and files; no view layers | Projects already scope what's shown |
| The selector's place | Always open in the top bar | Folded into a folder icon among the tray's until its pin keeps it open, the status bar naming the project | The top bar keeps room for the workspace tabs |
| Where they're shown | The Outliner | The Resource Manager's left region, above the catalogues | It's where resources are already organized |

## Open questions

- **Sharing a project:** a backup takes projects and collections with the rest, without their variables ([sharing/importing.md](sharing/importing.md#what-only-a-backup-carries)). Can a shared package carry one, and what do its pointers to files become elsewhere?
- **Catalogues and chat folders as collections**, so there's one way to group things, once collections have been used for a while.
