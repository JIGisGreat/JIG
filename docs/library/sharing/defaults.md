# Default content

> Status: Implemented (`engine/jig/defaults/`, Preferences › Defaults).

JIG ships a starting set, so a new install has something that works and things to learn from. This page lists what it ships, where it lives, how it's copied in on first start, how JIG tells a default you changed from one you didn't, how defaults are reverted, restored and updated, and Delete Everything, which starts over with only the defaults.

The set holds workflows, prompts, skills and agents to use and learn from, two automations, the Home dashboard with its Welcome widget, the Inbox with first tasks, catalogues for them, and the window's workspaces. Every one is JIG's own, by **JIG** under **CC0-1.0** (public domain), so it can be changed, shared and built on with no conditions, and Share Assets has nothing to ask about it:

| Default | Shows |
|---|---|
| **Summarize Text**, **Summarize a File** | Summarize Text, in *Utilities*: the Summarize prompt and a model, empty for the default chat model; Summarize a File: Load File → Summarize Text, linked → Save Text |
| **Default Behaviour** | The behaviour new agents start on: Agent Input → Compact History → Agent → Agent Output, its tools through Agent Memory, and Name Chat on its Group Output ([ai/agents/agents.md](../../ai/agents/agents.md#default-content)) |
| **Dynamic Context** | The second behaviour: the default's, with Chat Context after Compact History ([ai/context.md](../../ai/context.md#two-default-behaviours)) |
| **Agent Memory** | A workflow asset in *AI/Agent Tools*: an agent's tools with Remember and Recall joined in when Memory is on and the chat isn't temporary |
| **Name Chat** | A workflow asset in *AI/Agents*: a chat named by its agent's model after the first reply, through Update Chat ([ai/agents/agents.md](../../ai/agents/agents.md#default-content)) |
| **Describe Asset** | A workflow asset in *AI/Agents*: an asset's description drafted by the default chat model, for Draft Description ([assets.md](../assets.md#drafting-a-description)) |
| **Chat Context** | A workflow asset in *AI/Context*: what Search Chat History finds that the history doesn't have, sent after its summary ([ai/context.md](../../ai/context.md#two-default-behaviours)) |
| **Compact History** | A workflow asset in *AI/Context*: a history kept within the model's window, its older part summarized ([ai/context.md](../../ai/context.md#compaction)) |
| **Generate Image** | A workflow asset in *AI/Images*: the image nodes joined to make a picture from a prompt with the default image model, or the model files chosen in its inputs, as ComfyUI's KSampler does ([ai/models/generating-images.md](../../ai/models/generating-images.md)) |
| **Render Sequence** | A workflow asset in *Media*: Load Sequence → Save Media, a sequence made a video file, which the Video Sequencer's Render Video runs ([nodes/sequences.md](../../nodes/sequences.md#render-sequence)) |
| **Render with Blender**, **Export with Blender**, **Run Script in Blender** | Workflow assets in *3D/Blender*: Blender's own jobs, Blender run in the background through Run Command ([nodes/geometry/files.md](../../nodes/geometry/files.md#blenders-jobs)) |
| **Remember**, **Recall** | Workflow assets in *AI/Agent Tools*: an agent's memory, as embeddings in the database |
| **Core**, **Summarize**, **Summarize Conversation**, **Proofreader**, **JIG Help** | Prompts: the Assistant's, the summary's, Compact History's, the Proofreader's and JIG Help's |
| **Prompt Architect**, **Skill Architect**, **Widgets** | Skills, in *Utilities*, for writing prompts and skills with an agent, and for showing widgets in a chat ([ai/skills/features.md](../../ai/skills/features.md#the-widgets-skill)) |
| **Assistant**, **Proofreader**, **JIG Help** | Agents, with no model chosen ([ai/agents/agents.md](../../ai/agents/agents.md#default-content)) |
| **Clear Temporary Chats**, **Clear Old Branches** | Workflows in *Maintenance*, and the automations that run them at start-up and each night at 1:00 in the system's time zone ([ai/agents/chats.md](../../ai/agents/chats.md#temporary-chats)). They're JIG's own housekeeping, so the Calendar leaves their runs out |
| **Home** | The dashboard a new install opens on: the Welcome widget, a chat with the Assistant and the Inbox ([editors/dashboard/home.md](../../editors/dashboard/home.md#the-default-home)) |
| **Inbox** | The task list, with first things to try |
| **Simple Site** | Seven layouts in *Sites*: a header and a footer widget, a site template and two page templates, a post template and a Posts index drawn in it, which New Simple Site appends for a site ([sites/a-site.md](../sites/a-site.md#starters)) |
| Workspaces | Saved workspaces in *Workspaces*: Chat, Tasks, Automation, Resources, Workflows, Agents, Layouts, Sites, Database, Files and Terminal, which a new install opens with, and Calendar, Contacts, Mail, Images, Media, 3D and the Canvas, which **+** offers ([editors/window/workspaces.md](../../editors/window/workspaces.md#adding-a-workspace)) |

## Where they live and seeding

- **Where they live:** `engine/jig/defaults/`, as a package's contents laid out as files:
  - `workflows/*.json`, `prompts/*.md`, `skills/<id>/` (its `SKILL.md` and files);
  - `agents/*.json` (an agent's pictures in `agents/<id>/`, a dashboard's likewise), `automations/*.json`, `dashboards/*.json`, `layouts/*.json`, `tasks/*.json`;
  - `workspaces/*.json`: a saved workspace's document, with `startup` and an `order` for the ones a new install starts with, its description, catalogue and asset metadata. None names a folder, a file or a catalogue of content: the Files workspace's File Browser opens the files folder, and the Resource Manager's shows every catalogue;
  - `catalogues.json`;
  - and `retired.json`: what earlier versions shipped and this one doesn't ([Withdrawn defaults](#withdrawn-defaults)).

  They're part of the installed app (the Python package and the Docker image), so they're always there. Nothing is downloaded.
- **Ids and tasks.** Default ids are readable (`default-recall`, `assistant`) and unique across kinds, since Restore Default names one by its id alone. A shipped task has no times or history: it gets them as it's seeded. A task list's default is its shipped tasks. Restoring one puts them back, keeps the user's own, and leaves one moved to another list there. A list with none of them (an Inbox from before one shipped) reads as new.
- **Tests' own.** `JIG_DEFAULTS_DIR` names another folder, read at start-up. The browser suite and perf seed their own fixed set (`e2e/defaults/`), so the shipped ones can change without them.
- **Seeding.** On first start (no data folder yet), the engine:
  - copies each default into its place in the data folder (the workflows into `data/workflows/`, the prompts into `data/prompts/`, and so on, with agents' pictures);
  - replaces the empty Inbox the task store makes with the shipped one;
  - adds the catalogues;
  - makes the files folder, so the Files workspace opens on it;
  - and writes the layout: Home first, showing the Home dashboard, then the start-up workspaces, each tab remembering its saved workspace.

  A shipped workspace this install has never had is added as a saved workspace at any start, not only the first, so one a newer JIG ships is offered by **+** at once. One the user deleted stays deleted. One whose name a saved workspace of the user's has already is given a free name (`Mail.001`), and still reads as unchanged.

  From then on they're the user's files, edited and deleted like any other. This is Blender's startup file: the defaults are a starting point, not a protected part of the app.
## Changed, reverted and updated

- **Knowing what changed.** `data/defaults.json` keeps a fingerprint of each default as seeded, except the catalogues. A workspace's is of its saved workspace, not of a tab added from it.
  - Documents are fingerprinted as their models write them, so disabling an automation or choosing the Assistant's model counts as a change.
  - A prompt or a skill is fingerprinted as what its file says, however its front matter is laid out.
  - A task list is fingerprinted as its shipped tasks alone, without their times and history. So ticking one off is a change, and adding one's own isn't.
- **Its state.** A default is:
  - *unchanged* while its content matches. Locking doesn't count as a change, and neither does the format version: a copy is migrated as it's read, so it still matches what it was seeded from;
  - *changed* once the user edits it;
  - *deleted* if it was seeded and is gone;
  - *new* if this version of JIG ships it but it was never seeded.

  The node editor's workflow browser and File › Open mark changed defaults.
- **Revert to Default** (File menu, on a changed default) restores the shipped copy after asking, replacing the open copy's unsaved changes too. A locked default isn't reverted. Changes the user wants to keep should go in a copy first.
- **Restore Defaults** (Preferences › Defaults, or File › Restore Defaults…) lists every shipped default with its state, and brings any back: Revert for a changed one, Restore for a deleted one, Add for a new one. **Restore Shipped Assets** there brings them all back at once, without touching the user's own workflows. It's Blender's Load Factory Settings, renamed because it restores what JIG ships, never Preferences. A deleted default is never restored on its own.
- **Updates.** When a newer version of JIG ships a newer version of a default:
  - an *unchanged* seeded copy is updated to it at start-up, since it was never the user's work, and the log says so;
  - a *changed* one is left alone and listed in Restore Defaults, where the user can revert it to the new version or keep theirs;
  - new defaults are listed there too, and added only if the user chooses. An install that existed before defaults shipped sees them all as new;
  - when an updated default uses one this install hasn't got (an updated Assistant naming a prompt new in this version), that one is added too, with its catalogues.
- **Renamed defaults.** `default-agent` became `default-behaviour` before v0.1. Links to it follow as documents are read ([graph/model.md](../../graph/model.md#versions-and-migration)).
- **Workspaces** are tracked as saved workspaces. A tab is the user's view state, so moving its panes changes nothing until **Update Saved Workspace** writes it to its saved workspace, which is then *changed*. An install from before they shipped as saved workspaces gets them at its next start; its tabs keep their layouts. The one exception is the Files tab's File Browser: one still at `/files`, the folder it opened before, on an install whose files folder is elsewhere and that has no `/files`, opens the files folder from then on.
- **Catalogues revert by path.** A renamed default catalogue is moved back; a deleted one comes back with its id.

## Withdrawn defaults

A newer JIG may stop shipping a default an earlier one did, as the testers' feedback tooling went before the public release. `retired.json` lists them: documents by kind, a shipped list's tasks by list, and catalogues.

- **At start-up,** before the defaults are updated, each withdrawn default still exactly as seeded (its fingerprint in `defaults.json` matching) is deleted, and the log says how many.
- **One the user changed is kept,** as is a locked workflow: it's the user's from then on. Either way, `defaults.json` forgets it, so it isn't looked at again and Restore Defaults doesn't list it.
- **A withdrawn task** counts as one of its list's shipped tasks when the list is compared, so an Inbox untouched since it was seeded is still unchanged and is updated, the withdrawn task going with the rest of what it shipped. Restore Default drops one too.
- **A withdrawn catalogue** is deleted after the defaults are updated, while it's at its shipped path, holds no other catalogue and has nothing filed in it, so a kept workflow keeps its place.
- **Variables are never removed.** Preferences' variables aren't defaults: whatever one holds, the user set it.

**Essentials:** the defaults are also a read-only asset library, as they shipped, to link or append from, as Blender's Essentials are ([assets.md](../assets.md#asset-libraries)). Seeding suits what's meant to be changed; Essentials suits what's used as it is.

## Delete Everything

Restore Shipped Assets keeps what the user made. **Start Over › Delete Everything** (Preferences › Defaults) is for starting again: everything goes, and only the defaults come back, as on a first start.

- **What goes:** every workflow, catalogue, agent, skill, prompt, dashboard, widget, automation and task list; the [Imports](importing.md#the-imports-list) list; the chats and every table in the database (the user's and JIG's own); saved workspaces; the asset libraries added in Preferences, with the private copies of their packages in the cache (Essentials stays; the folders themselves are never touched); the window's layout with the Preferences kept in it (themes, Interface); the result cache; and files dropped to import. Every run is stopped first, and the queue's finished runs are cleared with the workflows they ran.
- **Asked for**, each with a switch in the dialog:
  - the environment variables set in Preferences go back to the system's (they can hold an address or a key the user still wants);
  - the files folder is emptied (it's the user's files).
- **Never the home folder, while developing.** With `JIG_PROTECT_HOME` set (docs/editors/file-browser/nodes.md), if a folder it would empty (the files folder, or JIG's data folder) is the user's home folder or one it's in, as a files folder set to `~` would be, it refuses before anything goes, and says why (`files.protected`).
- **Kept:** the log, which says it happened, and the engine's own settings files beyond the variables.
- **Confirming, with sign-in on:** the code from the authenticator, in six cells as signing in takes it, under a line asking for it.
  - Delete Everything is enabled once the code is whole. The engine checks it before anything goes, as one of the account's tries ([sign-in/signing-in.md](../../architecture/sign-in/signing-in.md#signing-in)), so wrong ones are slowed and blocked as a sign-in's.
  - A wrong one says so, and the dialog opens again with its switches as they were.
  - The code isn't used up, as a sign-in's is: it lets no one in, the session being the user's already.
  - A recovery code doesn't do. With the authenticator lost, set up a new one first ([recovery](../../architecture/sign-in/account.md#recovery)).
- **Confirming, with sign-in off** (or no account): the user types “delete everything”, in the language shown, as the line above the field says. It's a large field with the words centred, as a one-time code is typed. The engine refuses the request without those words in English, which the editor sends once they're typed, so nothing else can do it by accident. `GET /api/account`'s `confirm_with_code` says which it asks for. Every window then loads again.
- **No node** (`POST /api/delete-everything`, listed in `PARITY` with why). It would delete the workflow running it, and no agent should be able to start over for the user.
- **Nor a token.** It's refused one with `403` `session_only`, as what's the user's alone is ([operations/how-it-works.md](../../architecture/operations/how-it-works.md#the-exceptions)), code or not (`api/start_over.py`).
