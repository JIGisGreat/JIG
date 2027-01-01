# How operations work

> Status: Implemented (`engine/jig/operations/`).

Everything the UI can do to the user's data is an operation, reached the same way from the UI, from nodes and by agents. This page covers the rule and the three ways in, how an operation is built from a domain module with thin adapters around it, how every view is kept current as data changes, what isn't an operation, and the exceptions that only the user can do.

## The rule

Every capability that reads or changes the user's data is an **operation**: one method of the engine's `Operations` (the `operations/` package, a module per domain joined into one class). It's reached three ways, all through the same method:

```mermaid
flowchart LR
    UI[Editor UI] -->|HTTP API| OP[Engine operation]
    N[Node in a workflow] --> OP
    A[Agent] -->|calls a workflow asset as a tool| N
    S[Automation / widget / chat] -->|runs a workflow| N
    OP --> D[(Files, workflows, assets, tasks, …)]
```

- **The UI** calls the operation through an API endpoint.
- **Workflows** call it through a node.
- **Agents, automations and widgets** run workflows, so they reach operations through nodes. A capability with a node is available to all of them automatically.

This is Blender's operator model: every button runs an operator, and Python calls the same operator (`bpy.ops`). JIG's operators are engine operations, and its scripts are workflows.

## Shape

**Logic in modules, one front door, adapters at the edges.**

- The **domain modules** hold the logic: `storage.py` (workflows), `library.py` (assets and catalogues: making parents, free names, moving what's inside), `environment.py`, `files/` (files and folders), `process/` (commands and terminals), `automations/`, `tasks.py`, and new ones as features arrive (`agents/`, `chats/`).
- **`Operations`** is the one way in. Each method calls a domain module, then does what every change needs: it records the change in the log with its **cause** ([logging.md](../logging.md#activity-records)), and announces it to the editors ([Keeping views current](#keeping-views-current)). Errors are `NotFound` or `Invalid` (`operations/errors.py`), with a message for the user. They're raised as a message id with its values, so the editor can translate them ([i18n/engine.md](../i18n/engine.md#the-engines-messages)).
- An **API endpoint** is a few lines: it reads the request, calls the operation, and maps `NotFound` to 404 and `Invalid` to 400.
- A **node** is a few lines too: it calls `self.ctx.ops.<operation>(…, self.ctx.cause)` ([graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#run-context)). Its errors are node errors.

**Causes.** An operation called from the API is the user's, with the editor tab it came from (the `x-jig-client` header each tab sends). One called from a node names the run, its workflow and the node: `{"kind": "run", "run", "workflow", "node", "label"}`. Either carries a `project` and `collection` when it's in one, and what it makes joins them ([library/projects.md](../../library/projects.md#runs-carry-their-project)). Info shows "by “Workflow” › Node", and the log files keep it.

**Adapters are written by hand,** with a parity table instead of generation. Nodes want their own labels, socket layouts and defaults, and endpoints their own REST shapes.

- `PARITY` (`operations/parity.py`) lists each capability with its endpoints and nodes, or why it has no node ([Where things stand](parity.md)).
- `NOT_OPERATIONS` lists the endpoints that serve the editor rather than the user's data (suggested values, the layout).
- `test_every_data_endpoint_has_a_node_or_a_reason` fails when an endpoint is in neither list, when a listed endpoint or node doesn't exist, or when a capability has no node and no reason. So a new endpoint can't be added without deciding its node.

**Operation nodes follow the graph rules** ([graph/execution/running.md](../../graph/execution/running.md#group-output-semantics)):

- They're grouped by domain in the Add menu ([editors/node-editor/editing.md](../../editors/node-editor/editing.md#placing-nodes)): Resources (Workflows, Automations, Prompts, Assets, Projects, Sharing), AI (Agents, Tools, MCP, Skills, Chats, Models), Communication (Accounts, Calendars, Tasks, Contacts, Mail), Design (Dashboards, Layouts, Themes, Fonts, Sites), Data (Database, Records), Documents (File) and Utilities › System.
- A node that **reads** data that can change is `cache=False`.
- A node that **changes** data declares `side_effects="…"` ([graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#shape)), which turns its cache off. It has an output (the path, id or key it changed), so it can be linked toward the Group Output. Unlinked, it doesn't run.
- Values that mustn't be recorded (an environment variable's value) are `secret` sockets ([logging.md](../logging.md#values)).
- Paths resolve through `ctx.path()`, so nodes and the UI agree on where things are.

## Keeping views current

Workflows, other tabs and the API change data too, so an editor never assumes it made every change. Every operation that changes data announces it on `/api/events`:

```jsonc
{ "type": "changed", "what": "workflow", "id": "6f1c…", "action": "saved", "by": { "kind": "user", "text": "you", "client": "…" } }
{ "type": "changed", "what": "catalogues", "by": { … } }
{ "type": "changed", "what": "environment", "name": "OLLAMA_HOST", "by": { … } }
{ "type": "changed", "what": "files", "paths": ["/home/me/JIG/notes", "/home/me/JIG/notes/a.md"], "by": { … } }
```

The editor's modules subscribe (`onDataChange` in `engine.svelte.ts`) and refresh from these, whoever made the change, including the tab's own saves:

- **Workflows:** the saved list and the asset library are read again, and linked instances in open workflows follow the new saved version ([graph/groups.md](../../graph/groups.md#linked-workflows)).
- **An open workflow changed elsewhere** (another tab, the API, a workflow) is handled as Blender handles a file modified outside it.
  - With no unsaved changes, it's reloaded, with a message saying who changed it. Changed by a run, it follows as one undo step named for the run.
  - With unsaved changes, the user is warned, and saving asks whether to overwrite or reload ([whole-document writes](#whole-document-writes)). A run's save or other change to it is refused, as windows tell the engine which workflows they have ([ai/building-workflows.md](../../ai/building-workflows.md#open-workflows)).
  - Deleted elsewhere, it stays open, marked unsaved.
  - Renamed or filed and nothing else, from the version the tab read, the announcement says so (`place`, with `was` and `revision`): the tab takes the name or catalogue in as saved, its own unsaved edits kept, with no message ([editors/window/saving-and-undo.md](../../editors/window/saving-and-undo.md#saving)).
  - A tab ignores these for its own changes (its client id).
- **Catalogues:** the library is read again. **Environment:** Preferences reads the variables again.
- **Agents, skills, prompts and chats:**
  - The announcements are **agents** (`agents`); skills and prompts (`assets`; a prompt also `prompt`, with its key and `action`, which open workflows linking it follow); **chats** (`chats`, with the chat's id and `action`: `created`, `updated`, `message`, `replied`, `deleted`); and **chat folders** (`chat_folders`).
  - The agents, the library, the Chats list and its folders, and an open chat are read again. A chat deleted elsewhere says so.
- **Approvals** (`approvals`, `asked` or `answered`): the questions waiting are read again.
- **Tasks** (`tasks`, with the `list` and `action`): a change in place carries the tasks changed (`order: false`, `tasks`), tasks made or moved carry themselves with the task each goes after (`after`) and the ids moved out (`removed`), and a delete the ids gone (`removed`), each with the list's counts, and the editor puts them in place of its own copy, its own makes and moves too; anything else, or more than 1,000 tasks, and every list is read again ([automation/tasks.md](../../automation/tasks.md#operations-and-nodes)). The editor holds the lists raw, a list changed being a copy, so a change to one task among 10,000, or a task moved among them, is drawn in under 100 ms, where reading them all again took most of a second.
- **Files:** announced too when a program outside JIG changes a place a window shows, with `by: { "kind": "outside" }` ([file-watching.md](../file-watching.md#how)). A File Browser showing one of the folders touched lists it again. An open text whose file changed is reloaded, or, with unsaved changes, marked, as an open workflow is ([editors/text-editor/files.md](../../editors/text-editor/files.md#open-texts)).
- **After reconnecting**, the editor treats everything as changed (`what: "*"`), since it may have missed announcements. Back from an engine's restart, every store that's loaded reads itself again, as do the node types, the library, the asset libraries and the files a viewer shows. So nothing stays as it was while the engine was away.
- **A burst is handled once.** A large import, an update, or an import's Remove announces each workflow it writes or deletes, a thousand at once.
  - What a module reads again for them (the saved list, the library, the agents, the defaults, an open workflow's links) is read once at a time, and once more after if more came meanwhile (`coalesced`, `src/lib/utils/coalesced.ts`). So a thousand announcements read each thing twice.
  - Info adds the log's entries in batches.
  - The engine hears its own writes in one lookup a path ([file-watching.md](../file-watching.md#how)), so a thousand files written don't hold up the announcements.

## Whole-document writes

A few documents are written whole: the window's layout, a dashboard's placements (and the undo that puts them back), a saved workflow, a Web Template's draft. Two tabs, an agent, a node or an undo can each hold an older copy, so a write that ignored what's saved would replace a change it never saw (last writer wins). So each has a **revision**, the SHA-256 of its file (`revisions.py`, the same hash a file's `expect` takes, as the Video Sequencer's undo sends it), which a reader is given and a write sends back as `expect`:

- **The layout:** `GET /api/layout` answers with `X-Revision`; `PUT /api/layout?expect=<revision>` answers with the new one. **A dashboard:** its `revision`, sent as `expect` in the `PATCH` body. **A workflow:** `GET /api/workflows/<id>` answers with `X-Revision`, and the `PUT` takes `?expect=` and answers with the new one (so do Lock, Unlock and Move to New Workflow).
- **A Web Template:** Get Layout's and Update Layout's answers have its `revision`, and the `PATCH` takes `?expect=`. The Layout Editor's save sends it, so a draft holding a parameter's old name doesn't undo a rename made since.
- The engine refuses a write whose `expect` isn't the revision now (`Changed`, 409, code `changed`), leaving the document as it is. Check and write happen together, under one lock (`revisions.held`), which every write of these documents takes: the stores' (`WorkflowStore`, `DashboardStore`) and the layout's own, so a Lock, a rename, a catalogue change, an area widget's save, an import or the defaults can't land between another's check and its write. Those that read a document and write it back (Lock, Unlock, a group's rename or asset, Move to New Workflow, a catalogue change) hold it from the read, and the revision a write answers with is read before it's let go. A write that sends no `expect` replaces what's there: **nodes and agents send none** (Write Workflow, Update Dashboard), as they change the document as it is.
- **What each editor does when refused:**
  - **The window** makes its change again over the newer layout and saves that, once; refused again, it shows the saved layout and says so ([editors/window/saving-and-undo.md](../../editors/window/saving-and-undo.md#saving)). Each layout save is announced (`window`, with its revision), so other tabs take it up before their next save; and a tab's save made as the page closes isn't refused for its own save still in flight (`revisions.OwnWrites`).
  - **A dashboard** shows the saved one again and says the change wasn't saved. A window reads a dashboard in turn with its own writes to it, and never shows a read begun before one of them answered. A change is announced with its revision, which a window that has it already doesn't read again; an area widget's save (view state) is announced with the revision it replaced too, so a window that had that one takes the new one rather than being refused for it. Undo and redo expect the revision this window's own last write left, so one that would undo another's change (an agent's placement) is refused, with the history's message, and stays where it was.
  - **A Web Template** in the Layout Editor asks as a workflow does; Auto Save warns once and leaves it unsaved. A rename made in the same window moves the draft's revision with it.
  - **A workflow** asks, *Overwrite* or *Reload*: Overwrite saves it as the user has it, Reload shows the other version and drops the unsaved changes. A save nobody asked for (Auto Save, the save before Lock or Move) never asks: it leaves the workflow unsaved, with a warning.

## Not operations

- **View state** (selection, zoom, which editor an area shows, panel sizes) is the window's, not the user's data. It needs no node, apart from [Show](window.md#show), which a workflow uses to show something.
- **Editing an open workflow's graph** happens in the editor, on the document in memory. Its edits aren't operations. Workflows and agents that build or change other workflows write the document whole, and save it with Save Workflow ([ai/building-workflows.md](../../ai/building-workflows.md), [DECISIONS.md](../../DECISIONS.md) 78). Locked workflows are kept from them.

## The exceptions

A few things the UI does are the user's alone, with no node and no operation a workflow or an agent can call. Granting any of them to automation would undo what it's for. Each is deliberately not a method of `Operations`, so it isn't on `ctx.ops`, and `PARITY` lists it with the reason it has no node. Any further exception needs the same justification, and is listed here.

**A signed-in session's, never a token's.** Unlocking, trusting a signer, trusting an MCP server, signing a package, changing the limits on what goes out, `allow_untrusted`, answering the first-start notice and answering an agent's approval ([ai/tools/approving.md](../../ai/tools/approving.md)) are refused to a request that comes with an API token, with 403 and the code `session_only`, whatever else it sends. A token is how scripts and MCP clients reach JIG, and what's kept from nodes is kept from them too. `the_users_only` in `api/common.py` is the one check, which each of their endpoints makes first ([sign-in/sessions.md](../sign-in/sessions.md#api-tokens)).

**Unlocking a workflow** ([graph/model.md](../../graph/model.md#locked-workflows)) is a UI action with no node, and no operation workflows can call. A lock that a workflow could undo wouldn't protect anything, and protecting workflows from automated changes is worth more than parity here. Locking has a node; unlocking doesn't.

In the engine, unlocking is `unlock_workflow()` in `operations/workflows.py`, deliberately not a method of `Operations`, so it isn't on `ctx.ops`. Its endpoint takes only a signed-in browser's request carrying the editor's client header and `"confirm": true`, which the editor sends after asking.

**The account** ([sign-in/account.md](../sign-in/account.md#operations)): signing in, the password, the authenticator, recovery, sessions and API tokens. A workflow that could change them could lock the user out or let someone in. So they have no nodes and aren't methods of `Operations`, and `PARITY` lists them with that reason.

**Trusting a signer** ([library/sharing/signing.md](../../library/sharing/signing.md#trusted-signers)). Adding a key to the Trusted Signers is lasting trust in everything that key signs later, which an agent shouldn't grant, any more than it could unlock a workflow. It's `trust_signer()` in `operations/signing.py`. Its endpoint (`POST /api/ssh/signers`) takes only a signed-in browser's request with the editor's client header and `"confirm": true`, sent once the user has confirmed the key's fingerprint. Listing and removing signers have nodes, since removing one only takes trust away ([DECISIONS.md](../../DECISIONS.md) 79).

**Trusting an MCP server** ([safeguards/untrusted-content.md](../safeguards/untrusted-content.md#trusted-mcp-servers)). A trusted server's results don't make an agent's side effects ask, so a workflow or an agent that could trust one could switch off the question meant to stop it. It's `trust_mcp_server()` in `operations/mcp.py`, and Change MCP Server refuses `trusted`. Its endpoint (`PUT /api/mcp/servers/{id}/trusted`) takes only a signed-in browser's request with the editor's client header and `"confirm": true`, sent by Preferences' Trusted switch. Changing what the server runs or its address turns it off.

**Signing a package** ([library/sharing/signing.md](../../library/sharing/signing.md#signing)). A signature lends the user's trust to everyone who trusts their key, who then imports the package through Import File unasked. So a workflow or an agent that could sign what it wrote could pass anything off as the user's. The export nodes write unsigned packages, keeping Version and Package Id. Signing is `export_signed()` and `download_signed()` in `operations/signing.py`, which the export endpoints call only for `sign_package_with`, from a signed-in browser's request with the editor's client header ([DECISIONS.md](../../DECISIONS.md) 81).

**Raising the limits on what goes out** ([safeguards/what-goes-out.md](../safeguards/what-goes-out.md#the-limits)). The limits are what keeps JIG from being a bigger attack tool than what its user already has, so a workflow or an agent that could raise them, or a planted instruction that told one to, would undo them. Reading them and lowering them need nothing, but neither has a node either: the limits are kept with the account. Changing them is `set_limits()` in `operations/outgoing.py`, which the endpoint (`PUT /api/account/limits`) calls only for a signed-in browser's request with the editor's client header, and, to raise any, the password and a code again (`"confirm": true` with sign-in off). Whatever asks, the engine refuses a value past its ceiling in the code, and the change is in the security log.

**Answering the first-start notice** ([safeguards/image-safety-check.md](../safeguards/image-safety-check.md#the-notice)) is for the person who opens JIG. `POST /api/notice` needs no session until the account is set up, and one after; it takes only the editor's client header, and refuses a token.

**Importing what no trusted signer signed** ([library/sharing/signing.md](../../library/sharing/signing.md#checked-at-import)) is a part of an operation rather than a whole one. Importing has a node, Import File, but it never takes `allow_untrusted`, as it never takes the Keep ticks or the window's layout. So a workflow or an agent imports only what a key the user trusts signed, and the user imports anything else from File › Import once they've seen it. Adding an asset library is the same: Add and Change Asset Library take a library whose packages a trusted signer signed, and only Preferences sends `allow_untrusted`, once the user has said so ([library/assets.md](../../library/assets.md#asset-libraries)).
