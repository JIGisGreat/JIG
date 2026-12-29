# Operations on the window

> Status: Implemented (`operations/finding.py`, `operations/showing.py`, `operations/notifying.py`, `operations/playing.py`).

A few operations reach the user rather than their data: finding anything made, showing something in the window, telling the user something, playing a sound, and playing Media. This page covers each, with its endpoint and node.

## Find Anything

Find Anything is one search of what's been made, by name, description and tags, for the command palette and for agents, whose tool it can be (`operations/finding.py`).

**What it finds:** workflows and behaviours, agents, skills, prompts, dashboards, widgets, themes (the built-in ones too) and fonts, image resources, chats (by title; Search Chat History finds what was said), task lists and tasks, events, contacts, automations, projects and collections, the pages of JIG's docs (by title and what they cover; Search Docs finds what they say), and folders and files by name. Mail and files' contents need indexes of their own.

- **Closest first, as the editor's search finds** (`matching.py`, the twin of `utils/search.ts`): each word in a name, a description or tags, closely or with a typo, with the name counting most. An empty query finds everything, by name.
- **A limit of each kind** (10 unless asked, at most 100), so many of one kind don't crowd out the rest, with how many each `found` before the limit.
  - A result is its `kind`, `key`, `id`, `name`, the start of its `description`, and its `score`.
  - By kind, it also has its icon, a task's list, an event's calendar and start, or a contact's address book.
- **In the window's project**, or the run's for the node, it finds only what the project has, as its lists show it ([library/projects.md](../../library/projects.md#being-in-a-project)): a workflow by any of its link keys, a task list it has whole with its tasks, and the Inbox always; events and contacts by their calendar or address book; collections inside it; files in the folders it points to, and the files themselves.
  - Outside a project, files are found in the files folder and every project's folders.
  - **All Projects** finds everything, and another project or collection can be named.
  - Projects are always all found, to go to another, and so are the docs, which are the same in every project.
- **Read as it changes.**
  - Workflows, prompts, skills, agents, dashboards, widgets, themes, fonts and image resources are read from their files only when a file changes (`ReadCache`).
  - Chats', events' and contacts' names come from the database in one query each, scored in the engine. They're kept by their stores until one of their own changes, a new connection, or a search while the database isn't open (`database/kept.py`); nothing else writes JIG's own tables.
  - While the database can't be reached, those kinds are listed as `unsearched`, and the rest are still found.
- **Files' names kept per folder** (`operations/finding_files.py`, `files/names.py`).
  - Each folder searched is walked once, six folders down and 20,000 names at most, nearest first. It leaves out hidden ones, `node_modules` and `__pycache__`, and doesn't follow links to folders.
  - Its names are kept for 32 folders, the least lately searched dropped first, but never one the search just read. So a search of more isn't a walk of them all.
  - A change JIG makes or hears inside one (operations' `files` announcements) has it walked again before the next search, so what was just saved is found. Otherwise it's walked again in the background once a minute has passed, the kept names answering meanwhile.
  - Nothing is watched for this alone, as a tree's watches come out of the system's share ([file-watching.md](../file-watching.md#how)).
  - A file found carries its `path`, `folder`, `extension` and `mime`.

Endpoint: `GET /api/search?q=…` with `kinds` (comma-separated), `project`, `all_projects` and `limit`. Node: **Find Anything**, first in Resources › Assets, with Results, Found, Count and Unsearched. `npm run perf -- find` times it with 2,000 of each kind and a files folder of 20,000.

## Show

A workflow, an agent or a script shows one thing in the window, as the command palette opens it. So a dashboard can work as an app, and a run can take the user to what it made (`operations/showing.py`). What a window shows is view state, not the user's data ([Not operations](how-it-works.md#not-operations)). So Show isn't a change: nothing is announced as `changed`, and the log keeps it with its cause.

- **What it shows:**
  - what a key names, as Find Anything gives it (`agent:<id>`, `task:<id>`, a workflow's `lib:<id>:<group>`), so its results link straight in;
  - a workspace, `workspace:` and its name in any case or its id, switched to as its tab is;
  - a page of JIG's docs, `doc:` and its path, with a heading's anchor after it if wanted (`doc:docs/editors/window/forms.md#tooltips`), shown in a Docs editor ([editors/docs.md](../../editors/docs.md#the-docs-editor));
  - a file or folder by its path;
  - or an editor type, whose area is found or made.

  Each opens where the palette opens it ([editors/window/editor-types.md](../../editors/window/editor-types.md#opening-editors)), the editor's openers shared by both (`openers.ts`). A key that names nothing, or a path where there's nothing, is an error.
- **Which window:** the one that asked.
  - A window's events socket says which tab it is (its client id, as `x-jig-client` does for requests), and a run keeps the tab whose request started it.
  - So Run, a dashboard's button, a task's Run, an automation's Run Now and a chat's turn show in that window. The runs a run starts (Run Workflow's, an agent it asks, a task or automation it runs) show in their parent's.
  - The event, `{ "type": "show", "window", "target" }`, goes to every window, and only that one acts on it.
- **None from no window.** An automation's run, a background run (a dashboard's or a widget's data refreshing), or a script's request without a client id never changes what a window shows, as that would take the screen from under the user. Its Show is logged as not shown, and the node's Shown output is false. A run's is offered in the tray instead, "Daily Digest wants to show “Report.md”", which shows it when clicked ([Notify](#notify)). A script's request isn't, since nobody's run asked.
- **An agent asks first** (`side_effects`), since Show can swap an area the user is working in, as Open Editors' Swap Area does.

Endpoint: `POST /api/show` with `what` or `editor`. Node: **Show**, in Utilities › System › Notifications beside the tray's, with Item (what it showed, as Find Anything gives it) and Shown.

## Notify

A workflow, an agent or a script tells the user something (`operations/notifying.py`). It gives a title, a text under it, an icon (an Iconify name; a bell without one) and, optionally, what clicking it shows: a key or path or an editor type, as [Show](#show) takes them. It's one of two things:

- **Kept**, by default: one of the tray's notifications ([editors/window/tray.md](../../editors/window/tray.md)), kept in `notifications.json`. So it's data like the tray's others: announced as `notifications`, and listed and dismissed the same way (List Notifications and Dismiss Notifications too). It comes with a toast under the tray in every window, and a desktop notification when they're on. The newest 100 are kept. It says who told (`from`): the agent, automation or workflow of the run that raised it, "A workflow" for one without a name. The window heads a run's with that name, its toast and desktop notification too ("Assistant: …"), so it can't pass for JIG's own; a script's request is the user's, its title alone.
- **Toast Only:** a toast alone, under the tray, not kept. As a toast is view state, it's an event, `{ "type": "notify", "window", "notice" }`. It goes to the window the request or run came from, as Show's does, or to every window from none (an automation's run, or a tab closed since).

**Its sound** ([editors/window/tray.md](../../editors/window/tray.md#sounds)): `sound` is empty for a notification's (*notification*), `none` for none, or one of the window's 78 by name. The notification carries it, kept or toasted, so the window plays that one in place of its own. Saved workflows from before it make a notification's. The user's Mute, Notifications switch and Do Not Disturb still decide.

Do Not Disturb holds its toasts, desktop notifications and sound, as for the rest. It doesn't take the screen from under anyone, so **an agent doesn't ask first**, and an automation's run may notify. The log keeps each with its cause, once a run: a Notify in a repeat zone writes its line for the first pass, and again only for another title, as Play Sound does for another sound.

Endpoint: `POST /api/notifications` with `title`, `text`, `icon`, `show` or `editor`, `toast_only` and `sound`. Node: **Notify**, beside Show, with a Sound input (Default, None or any of the 78), and Notification (what was raised) and ID (empty for a toast) out.

## Play Sound

A workflow, an agent or a script plays one of the window's [sounds](../../editors/window/tray.md#sounds) by its name (`operations/notifying.py`, `SOUNDS`, uisfx.com's names, which a test keeps to the files in `static/sounds/`), with the pack the window has chosen.

- As a sound is view state, like a toast alone, it's an event, `{ "type": "sound", "window", "sound" }`. It goes to the window the request or run came from, or to every window from none (an automation's run, or a tab closed since). Nothing is kept.
- The window plays it as its event *A workflow plays a sound*, so Mute, that event's switch, Events and Do Not Disturb decide, as for a Notify's.
- An agent doesn't ask first, as for Notify, and the log keeps each with its cause.

Endpoint: `POST /api/sounds/play` with `sound`. Node: **Play Sound**, beside Notify, with Sound (one of the 78, *notification* by default) in, and Sound (its name, passed through to link toward the Group Output) and Heard (whether a window took it, with Mute off) out. Heard can't know what the browser does after: a tab nobody has clicked in yet still counts.

## Play Media

A workflow, an agent or a script plays Media's sound in the window: what Speak Text says, a song, a video's sound (`operations/playing.py`). An automation's Morning Brief can read itself aloud, with nobody opening it.

- **Where.** It's an event, `{ "type": "media", "window", "name", "playback" }`, to one window: the one the request or run came from, or, from none (an automation's run, or a tab closed since), the one used most recently, so it isn't heard twice or left playing where nobody stops it. Each tab says on its events socket when it's focused, or first clicked or typed in after losing focus (`{ "type": "used" }`), and opening counts too; the engine keeps the order, the latest last, and forgets a tab as its socket closes. Nothing is kept. Play Sound and Notify still go to every window from none.
- **What's played** is what a Preview plays ([nodes/media/recipes.md](../../nodes/media/recipes.md#playing-media)): `playback` is `media_playback`'s answer, the file as it is, or a proxy of the sound alone, an M4A in the cache made before it plays. A video plays its sound only: seeing it is the [Media Player](../../editors/video-player.md)'s. Media with no sound is refused, saying so.
- **How it plays.** In the background, under the master volume, with a line in the [status bar](../../editors/window/status-bar.md#playing-media) saying what's playing and stopping it when clicked. A new Play Media takes the place of the one playing. Starting dictation or a voice note stops it.
- **Mute silences it; Do Not Disturb doesn't.** Unlike Play Sound's, which are the window's own sounds and wait under Do Not Disturb, Media a workflow plays is played on purpose, as a song started by hand would be. Mute, the master volume at nothing, holds it back, and the window says so: *“brief.wav” wasn't played: sound is muted*. The engine reads Mute from the layout as it's saved, so Heard is false then, and the log says *Didn't play “brief.wav”: sound is muted*. A tab nobody has clicked in yet can't play it (the browser's rule), and says so.
- **An agent doesn't ask first**, as for Play Sound: it only plays what the user's files and runs already hold, and sends nothing anywhere. The log keeps each with its cause, once a run: *Played “brief.wav”*.

Endpoint: `POST /api/media/play` with `media`, a recipe or a path. Node: **Play Media**, beside Play Sound, with Media in, and Media (passed through, to link toward the Group Output) and Heard (whether a window took it, with Mute off) out. Heard can't know what the browser does after: a tab nobody has clicked in yet still counts.
