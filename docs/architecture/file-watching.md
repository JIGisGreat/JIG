# File watching

> Status: Implemented. The engine watches what windows ask for and announces changes made outside JIG (`files/watching.py`, `operations/watching.py`). File Browsers, file dialogs and Text Editors ask for what they show (`app/watched.ts`). Projects' pointers follow files moved outside JIG. A workflow, prompt or skill changed outside JIG is announced as that thing's change. The File changed trigger starts automations (`operations/file_triggers.py`, `automations/file_changes.py`).

The engine hears files and folders change, whoever changed them. So what shows them follows without Refresh, and file triggers start automations. Blender has no file triggers, so they follow **n8n's Local File Trigger**: what to watch, which changes, waiting for a write to finish, and a depth.

## The idea

JIG already announces every change it makes to files ([operations/how-it-works.md](operations/how-it-works.md#keeping-views-current)). So a File Browser lists again after a workflow's Save Text. What JIG can't see on its own is a file saved in another program, a download landing, or a sync client writing into a folder. Without watching, those wait for Refresh.

Watching closes that gap. The engine asks the system to tell it of changes in the places that matter, and announces them as it announces its own. So every view that follows JIG's changes follows these too, with nothing of its own to do.

The same changes start runs. A **File changed** trigger runs an automation when a file is created, changed or deleted in a folder, as a schedule runs one at a time ([automation/triggers.md](../automation/triggers.md#kinds)).

## What's watched

Only what something needs, never the whole disk. The engine keeps one set of places, each with the reason it's there, and watches all of them together. A folder is watched once, however many ask for it.

| Why | Watched | For how long |
|---|---|---|
| **Shown** | The folder each File Browser and file dialog shows, and the folders open in its tree; the file each Text Editor has open | While a window shows it |
| **A file trigger** | Its folder, with its subfolders to its depth | While its automation is enabled |
| **A project** | Its files' and folders' folders ([library/projects.md](../library/projects.md)) | While the project exists |
| **JIG's own** | The workflows, prompts and skills folders | Always |

**A window says what it shows** on its events socket, as `{ "type": "watch", "paths": [...] }`:

- Each message replaces the last, with 256 paths at most. A closed tab stops asking when its socket closes.
- Each editor gives its paths from an effect (`app/watched.ts`). The window's whole set is sent once the editors that changed it have said so, and again on reconnecting.
- A File Browser asks for a folder as it lists it, so little can happen unheard between the two.
- A file is watched through its folder, since a program that saves by replacing a file makes a new one.

**A change in one of JIG's own folders** is announced as that thing's change: `workflow` saved or deleted, `prompt`, and `assets` (a skill's folder or its `SKILL.md`). So an open workflow edited in another program is reloaded, or warns before saving over it, as it does for another tab's save, and the library and lists follow. Each store reads a file again once its time or size has changed (`storage.ReadCache`). A file there that can't be read (not text, not JSON, not a workflow) is reported in Info with the reason, rather than only missing from lists. The folders are made if they're missing, so they can be watched, and they're watched afresh after Delete Everything empties them.

## How

`watchfiles` hears the changes through the system's own notifications (inotify, FSEvents, ReadDirectoryChanges). It groups them until none has come for a moment (0.8 seconds at most), so a file written in many pieces is one change.

Two notifiers share the places: one for folders alone, and one for folders with their subfolders. Each runs on a thread of its own. A notifier checks whether its places changed between batches, never during one. When they have, a new notifier is made with the new places before the old one stops, so nothing that happens meanwhile is missed.

Where notifications don't reach, as on a network share or some container mounts, it polls every second. `JIG_WATCH_POLLING` makes it poll everywhere ([deployment/settings.md](deployment/settings.md#settings)); Info says so once as the engine starts.

- **Places come and gone.** A place that isn't a folder (a file, or a folder not there yet) is watched through its own folder. A watched folder that's deleted, or one that wasn't there and comes, is watched again as it now is. So a folder deleted and made again (by a checkout, or a sync client replacing it) is still heard. JIG's temporary files, the ones it writes and renames into place, are never news.
- **Cause.** A change heard from outside is announced as JIG's own are, as `files` with the paths and their folders ([operations/how-it-works.md](operations/how-it-works.md#keeping-views-current)), with `{ "kind": "outside" }`. It's shown as *outside JIG*. It isn't logged: Info has what JIG did.
- **JIG's own changes, once.** An operation that changes files tells the watcher the paths it changed as it announces them, with the automation whose run asked, through Run Workflow's runs too (`_wrote_files`). The workflow, prompt and skill stores tell it the file or folder they're about to write (`wrote`), and Delete Everything tells it the data folder. For five seconds, what's heard at those paths or inside them is marked as JIG's: it's left to that announcement, and given to file triggers with who made it. A path heard is looked up by itself and by each folder above it, so a thousand files written are heard as quickly as one. An operation in a thread may be heard as it writes, before it says so; that only lists a folder again.
- **Programs JIG runs.** Run Command, Python Script and Git may write anywhere in the folder they run in, which JIG can't name. So that folder is marked while they run and for two seconds after (`_writing`). What's heard there is still announced, but as made by the automation behind the run. A file another program writes there meanwhile is taken for that automation's too.
- **Moves.** The system reports a move as one path gone and another come. A pair in one batch with the same file (its device and inode, kept for every pointer as projects change) is a move. So a project's pointer follows a file or folder moved outside JIG, as it does for one moved in JIG ([library/projects.md](../library/projects.md#what-a-project-is)). A pointer gone in any other way, or back again, is announced as the project's items changing, so lists show it missing or not.
- **Limits.** Linux gives each user a number of watches (one per folder) and of notifiers, shared with every program they run. When either runs out, Info says so once, with the setting that raises it (`fs.inotify.max_user_watches` or `max_user_instances`), and the places are polled from then on.
- **At scale.** A 10,000-file folder is watched in under a millisecond and polled in 31 ms. A 1,000-folder tree with its subfolders is watched in 20 ms, and polled for about 1.5% of a core. A change is heard in 50 to 70 ms, or within the second when polled. When a window changes the places it shows, its notifier is replaced. The old one is given 100 ms to hand over what it heard (a poller 1.1 seconds, to look once more after the new one began), so a change made during the switch isn't lost.

## The trigger

```jsonc
{ "id": "a5b6", "kind": "file_changed", "folder": "~/Inbox", "pattern": "*.pdf", "depth": 0, "changes": ["created"], "missed": "skip" }
```

- **Folder**, and its subfolders to **Depth**: 0 for the folder alone, -1 for all, 32 at most. A relative path is in the files folder. A folder that isn't there yet is watched through its own folder, then itself once it comes.
- **Pattern**: globs separated by commas, matched against the name ignoring case; any name when empty. Hidden files and folders are left out, and so are partial downloads (`.part`, `.partial`, `.crdownload`, `.download`, `.tmp`) and `~$` files.
- **Changes**: created, changed, deleted, or any of them. Each trigger keeps its folder's files as it last saw them: names, sizes and times, 100,000 at most. A file heard counts as created, changed or deleted once it has stayed the same for two seconds (there or gone), compared with what was last seen. So a run doesn't read half a file, a file touched but not changed doesn't start one, and a file saved by replacing it is changed, not deleted and created. A folder moved in brings its files, each one created, and so does the trigger's folder when it comes.
- **Missed**: what was last seen is kept in `file-triggers.json`.
  - On starting, the engine finds what changed while it was down, and either skips it (said in Info and the automation's runs) or starts a run for each, oldest first, a hundred at most, as mail's trigger does.
  - A trigger that's new, changed, or enabled again starts from its folder as it is, as an enabled schedule starts from now. It looks at the folder again once the watcher has it, a moment later, so a file written in between is heard.
  - A folder that isn't there, or can't be read (a drive not mounted), keeps its files as last seen rather than taking them for deleted. When it comes back, what's different is found: as on starting if it was missing then, otherwise as heard.
  - The files as last seen are saved when they've changed, every five seconds at most, written in a thread.
- **Its own changes.** A file the automation's own runs wrote doesn't start it again, so a workflow that tidies its folder doesn't run forever. Its runs are its own runs plus the runs they started with Run Workflow, as the engine still keeps them. The watcher knows each write by who caused it (`_wrote_files`, `_writing`), and a file is looked at again as it settles, so a write heard before its operation said so is still its own. Other automations' writes, and the user's in JIG, start it as a change from outside does. A write of its own that goes on past the watcher's moment is still its own until the file stays the same.
- **Loops between automations.** One automation writing into a folder another watches, which writes into the first's, starts runs for ever, since each only skips its own writes. The limit on runs a minute stops it: the automation that goes past 30 is paused, with a message in Info ([automation/automations.md](../automation/automations.md#runs)).
- **Event data:** the file's `path`, `folder` and `name`, the `change`, and its `time` (when it was written, or when it was found deleted).
- **Overlap.** Each file is a firing. So with Skip, files that come while a run is still going are skipped, as new mail is; with Queue, each gets a run.

## Nodes

Nothing new: Create and Update Automation take a File changed trigger as they take the others ([automation/automations.md](../automation/automations.md#nodes)). Watching for a window isn't an operation on the user's data, so it has no node.
