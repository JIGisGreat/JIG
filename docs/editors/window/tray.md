# The tray

> Status: Implemented (`src/lib/app/tray/`, `engine/jig/operations/notifications.py`; SSH keys due in `ssh_rotation.py`). The clock and notification centre of Windows, GNOME and KDE, which Blender has none of.

The tray sits at the right of the top bar: the project selector, the speaker and a bell, then the clock. It collects notifications about your own things, such as new mail, reminders and tasks due. This page also covers the window's sounds, which the tray's speaker controls.

## What's in it

At the right of the top bar are the tray's icons, then the clock after them: the [project selector](../../library/projects.md#being-in-a-project) folded into its folder icon (or open, if kept so), the speaker, then a bell with how many notifications there are, beside the clock.

Notifications about your own things collect here: mail, events, tasks, chats and SSH keys due. What JIG's work needs from you (an agent's question, a run, the queue) is in [System Notifications](status-bar.md#system-notifications), in the status bar.

- **The clock** shows the time, and the date as Preferences › Interface › Tray sets it ([preferences/interface.md](../preferences/interface.md)):
  - **Date**: Off, Numbers or Month Name;
  - **Weekday**;
  - **Hours**: as the language has it, 12-hour or 24-hour;
  - **Seconds**.

  It's written as the language JIG is shown in writes dates and times. **Show Tray** off hides the clock and the speaker, though not the project selector. In a window too narrow for the clock beside the workspace tabs (under 45rem), only the icons show, and the tray's pop-up still heads the day.
- **The speaker** shows whether the [sounds](#sounds) are muted, and how loud the master volume is. Its pop-out is centred under it, as far as the window's edge allows. It has a speaker button beside its title, which mutes and unmutes them, then the master volume, and under it the events' and the interactions' own [volumes](#volumes), while each makes sounds, as full-size sliders with their names and values above them.
- **By keyboard,** the speaker and the bell are reached by Tab and opened by Enter or Space; the pop-out takes focus on its first control, and Tab past its last, Shift+Tab before its first, or Esc closes it and gives focus back to its button ([Keyboard](forms.md#keyboard)).
- **The pop-up** opens from clicking the bell or the clock. From top to bottom it has:
  - the day written out, centred, with **Do Not Disturb** under it;
  - a month, with a dot on each day that has events; clicking a day shows it in a Calendar editor;
  - the notifications, newest first, each with its icon, what it says and when, and × to dismiss it, with **Clear All**. Clicking one shows what it's about and dismisses it.

### The notifications

- **New mail:** one per mail account with unread messages that came to its Inbox since it was last seen: "New mail in Work", with who it's from and the subject, or "3 new messages in Work". It shows the Inbox in a Mail editor. An account's Inbox, or All Inboxes, shown in the workspace in front counts as seeing it.
- **Reminders:** each calendar reminder as it fires ([communication/calendar/reminders.md](../../communication/calendar/reminders.md#reminders)), until it's dismissed or its event ends. It shows the event.
- **Tasks due:** each open task assigned to you, once its due time comes, or at the start of its day for a task with only a date. It says the task *is due* at its time, *was due* once a minute or more has passed since that time (the engine lists a task only when it comes due, so one that has just come due still *is due*), and *is overdue* from the next day. It stays until the task is finished or it's dismissed; changing the task's due date brings it back when that comes. It shows the task in a Task editor.
- **SSH keys due:** each SSH key due to be rotated, once its Rotate After comes ([architecture/ssh-keys/keys.md](../../architecture/ssh-keys/keys.md#rotate-after)), until it's rotated or dismissed; changing its Rotate After brings it back when that comes. It opens Preferences › Connections › SSH Keys.
- **A new browser:** a sign-in from a browser not seen before, which, from where, and to sign it out in Preferences › Account if it wasn't you ([safeguards/automated-attacks.md](../../architecture/safeguards/automated-attacks.md#new-browsers)), until it's dismissed.
- **A site's forms full:** a site whose submissions table keeps as many as it can, so its forms take no more until some are deleted ([safeguards/automated-attacks.md](../../architecture/safeguards/automated-attacks.md#forms)), until it's dismissed.
- **Chat replies:** one per chat with agent replies not seen yet, with how many. It shows the chat, and the chat shown in the workspace in front counts as seeing it.
- **Workflows' own:** what a workflow, an agent or a script raised with Notify ([architecture/operations/window.md](../../architecture/operations/window.md#notify)), with its icon, title and text, until it's dismissed. A run's is headed with who told, "Assistant: …", "Daily Digest: …" or "A workflow: …" for one without a name, in the tray, its toast and its desktop notification alike, so what an agent or a workflow says can't pass for JIG's own; only a script's request (the user's own) is its title alone. It shows what it names, if anything. An automation whose Show had no window to show in offers it here: "Daily Digest wants to show “Report.md”".

**A toast shows where to look.** A new notification's toast shows at the top right, under the tray; System Notifications' toasts show at the bottom, as before. With the tray hidden, its toasts show at the bottom too, and System Notifications' Recent lists them. Desktop notifications, when they're on, are given for them too.

**Do Not Disturb**, in the pop-up and in Preferences, shows no toasts and no desktop notifications, except errors, warnings and an agent's question, and plays no events' sounds. Notifications are still listed and counted, and the bell has a line through it. While the sounds are muted, the speaker is crossed out.

**Kept in the engine** (`notifications.json`): what's been seen and dismissed, the reminders fired, the replies not seen, and workflows' own notifications (the newest 100). So every window agrees, and agents see the same list. Mail and replies from before the tray was first listed don't count. The nodes **List Notifications** and **Dismiss Notifications** do what the tray does.

## Sounds

> Status: Implemented: the events' sounds, the interactions' sounds, Play Sound and Notify's Sound (`src/lib/app/sounds/`, the library in `static/sounds/`). Blender makes no sounds; this follows the desktop's own event sounds (Windows', GNOME's) and, for interactions, macOS's and Android's optional interface sounds, a [departure](departures.md#departures-from-blender).

The window plays a short sound when something happens that you may want to know about and, if you turn them on, as you work.

**The library** is [uisfx.com](https://uisfx.com)'s: twelve packs (Minimal, Soft, Glass, Arcade, Mechanical, Organic, Dreamy, Sci-fi, Rubber, Cinematic, Studio and Zen), each with the same 78 sounds for a different feel, Mechanical by default. The library is CC0, and is credited in About's Acknowledgements though it doesn't ask to be. Its MP3s ship with the editor (about 5 MB), taken from the npm package `uisfx` 0.4.0 (`static/sounds/README.md`). Packs of your own aren't taken.

### Events

Events' sounds are on by default. Each is switched off on its own in [Preferences › Interface › Sounds](../preferences/interface.md#sounds), and all of them with Events.

| Event | Sound |
|---|---|
| A new notification in [the tray](#the-tray) (a task or SSH key due, a workflow's Notify), a reminder, or a workflow's toast | *notification* |
| A warning the engine toasts: a calendar's, address book's or task list's change not sent, as the server's copy changed too, or an account needing signing in again | *notification* |
| A run you started finished, from an editor or a task | *complete* |
| A run you started failed, a task couldn't run, or an automation told of its failure | *error* |
| An agent replied in a chat | *receive* |
| New mail | *receive* |
| An agent asks to use a tool ([ai/tools/approving.md](../../ai/tools/approving.md)) | *warning* |
| A model's download or conversion finished ([ai/models/model-store.md](../../ai/models/model-store.md)) | *complete* |
| A workflow's [Play Sound](../../architecture/operations/window.md#play-sound) | the one it names |

- A workflow's [Notify](../../architecture/operations/window.md#notify) makes the sound its Sound names in place of *notification*, or none, still under Notifications' switch.
- Runs make the sounds their toasts would. A viewer run (Ctrl+Shift+click, Run to Here, Live) makes none, nor do dashboards' and widgets' data runs. An automation's run makes one only as its Notify setting asks: *complete* when it says so of a success, and *error* of a failure.
- Every window open hears them, in front or not, as desktop notifications are given.

### Interactions

Interactions' sounds are off by default. They're turned on, and each switched off on its own, in Preferences. They're heard by one set of listeners on the window while they're on, none while they're off, and never by a component's own.

| Interaction | Sound | Heard |
|---|---|---|
| Pressing a button, a tab, a menu's item or a link, by the pointer or a key | *press* | a click on the window |
| Turning a switch, or a check box | *toggle-on* and *toggle-off*, or *check* and *uncheck* | the same click, by what it was |
| Opening and closing a menu, pop-over or dialog | *open*, *close* | the page's body, where they're put |
| Undo and redo | *undo*, *redo* | [the undo history](saving-and-undo.md#undo) |
| Deleting | *delete* | a step pushed that deletes, which says so with `deletes: true` (the sound never reads the step's name, which a language may put its verb last in; a check finds a step named Delete without it), or a change to several of which one does |
| Dragging a node and putting it down, or a node dropped from the Add list | *drag-start*, *drop* | the node editor's drag |
| A link let go on a socket, or a node dropped into a link | *snap* | the node editor's link and drag |
| The pointer coming onto a control, at most once every 80 ms | *hover* | the pointer, over the window |

### Playing them

- **Mute** silences every sound. **Do Not Disturb** silences the events but not the interactions, which are what you do rather than what comes to you. Mute and the [volumes](#volumes) are in the tray's speaker too, crossed out while the sounds are off.
- **One player** for the window, Web Audio's. Browsers play nothing until the page has had a click, a tap (on its release) or a key. Signing in gives one, so only a reload while signed in starts silent until then.
- **Fetching.** A sound is fetched and decoded the first time it's played, and kept while its pack is chosen. The events' sounds are fetched when the player starts and again as another pack is chosen, and the interactions' with them while they're heard.
- **Limits.** The same sound again within 80 ms is left out rather than played over itself, and at most eight play at once.
- **On a phone,** a sound plays only if the phone's own settings let the browser make sounds (a silent mode, or a site's sound turned off, silences it), and JIG is opened at an https address. One reached by plain http on the network, not `localhost`, may play none.

### Volumes

- **Events and interactions** each have a volume of their own, 100% and 50% by default, so notifications can be loud and clicks quiet. Within each, a pack's sounds are as uisfx mixed them, one louder than another as it should be.
- **The master volume** scales every source under it, media players too: the Media Player, a Preview's or a widget's video or sound, the Video Sequencer's mix and a reply read aloud each play at their own volume times the master's. So at a master of 50%, a player at 100% plays at 50%, and a change to it is heard at once in what's playing.
- **Mute** is the master at nothing, so it silences media players too (`state/master-volume.ts`).
