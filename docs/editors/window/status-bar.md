# Status bar

> Status: Implemented.

The status bar is the window's footer. It shows the project, the shortcuts for the editor under the pointer, the run in progress, and the engine's connection. Clicking its middle opens System Notifications, where agents' questions are answered. This page also covers the toasts that pop up over the window, and dictation, which shows here while it runs.

## What it shows

- **On the left:** the window's [project](../../library/projects.md#being-in-a-project) (*No Project* outside one), which the folded project selector doesn't say, then shortcut hints for the editor under the pointer: as many as fit whole, the rest left out rather than cut through. They follow what's under a still pointer too: after a key or a click (a workspace switched, Edit mode turned on), the area under where the pointer last was is the one they're for, as are the shortcuts.
- **In the middle:** the run in progress ([graph/execution/run-queue.md](../../graph/execution/run-queue.md)) or the last run's outcome (a chat's turn named by its chat, "The reply in “Garden plan”", not by its agent's behaviour), or for a few seconds a short note the window made without a toast: what an undo did (and, with a spinner, one still under way when it takes more than a moment, with how many more wait behind it), what Ctrl+C copied in the node editor, why a link let go on a socket was refused, or why a run couldn't start (`app/status-note.svelte.ts`). Such a note shows over a run's progress too, until it goes. Before it is a bell with the number of messages not seen yet, or a pulsing "1 waiting" while an agent waits for an answer. Clicking it opens [System Notifications](#system-notifications).
- **On the right:**
  - [dictation](#dictation), a reply [read aloud](../chat/composer.md#reading-aloud) and [Media a workflow plays](#playing-media), while they're on, each stopped by a click;
  - the **Voice Notes** button, which records a [voice note](../file-browser/previews.md#voice-notes) into Voice Notes, with its pop-up over it; while it records, it shows the time, and a click stops and saves it;
  - *You appear to be offline* while the syncs can reach none of their servers ([Offline](#offline));
  - then the engine connection and version.

**Read aloud.** Only the middle's text is announced to a screen reader, as it changes (a polite live region); the hints and the rest are read only when reached.

**Right-click it,** as in Blender, for System Notifications and what it shows besides the run: **Project**, **Shortcut Hints**, **JIG Version** (with the build after it) and **Voice Notes**, the button. All are on unless turned off, and a voice note being recorded shows either way. They're also in Preferences › Interface › Status Bar ([preferences/interface.md](../preferences/interface.md)). With the engine away, the status bar says so either way.

### Toasts

**Run toasts.** Running a workflow shows a toast that it started (or how many runs are ahead of it in the queue), and another when it finishes, fails or is cancelled, so the outcome is clear without an Info editor open. Blender reports operator results in the status bar the same way; the details stay in Info.

**A toast's buttons.** A toast can carry buttons that act on what it's about, such as Review for an agent's question, or Open for a reminder. Two or more sit on a row under its text, such as a rendered video's Open in Media Player and Show in File Browser ([sequencer.md](../sequencer.md#rendering-a-video)). Pressing one dismisses the toast. System Notifications' Recent keeps the toast's text, not its buttons.

**Repeats are folded.** A toast that says the same as one still shown (the same kind, text and buttons) isn't stacked under it: the shown one counts it, ×2, ×3, and its time starts again (`state/toast-repeat.ts`).

## Offline

> Status: Implemented (`engine/jig/online.py`, `operations/online.py`).

When the network goes, every background sync fails at once: each account's mail and folders, its calendars, address books and task lists, and each subscribed calendar. Rather than a warning from each, the status bar says once, in the warning colour, *You appear to be offline*, and Info says once which servers can't be reached (again only if one server becomes several). Pointing at it names them. Each sync keeps what went wrong on its calendar, list, folder or account, as always, and tries again when it's due; the first to get through takes the notice away, and Info says *Back online*.

- **What counts.** Only the network failing: a connection refused or cut, an address that doesn't resolve, no route, or no answer in time. A server that answers, even with a refusal of its own (an error status, a sign-in refused), shows the network works, so it isn't offline, and its error is said at once, as before. So does a certificate refused, or TLS failing any other way.
- **Every server at once.** It appears offline while each server asked in the last ten minutes couldn't be reached. One server down while the others answer isn't offline: its syncs' warnings are held ten minutes, in case the rest follow, then logged as before. A sync that gets through meanwhile says nothing, so a short drop leaves no trace.
- **One server.** When every sync set up asks the one server, JIG can't tell the network from that server, so the notice names it, *Can't reach mail.example.com*, rather than guess.
- **What isn't counted.** What's asked for directly, such as a chat's online model, an MCP server's tool or a download, says its own error where it was asked for.
- **In the engine,** the syncs tell `Online` how each request went; it works out the notice, logs it, and announces it on `/api/events` as `offline`, with the servers, which the window keeps (`engine.offline`). A window that opens is told it with the rest. It's held in memory, and an account changed or removed starts it afresh; a deleted calendar's, address book's or task list's server stops counting, unless another sync asks it.

## System Notifications

> Status: Implemented (`src/lib/app/NotificationsPanel.svelte`, `notifications.svelte.ts`, `outcomes.svelte.ts`). Called Notifications until the tray came.

Info has everything, in detail. System Notifications is the short version, and where questions are answered.

Clicking the middle of the status bar opens it as a pop-up from the bottom of the window, as clicking a report in Blender's status bar opens Info. Esc, the × or a click outside closes it. From top to bottom it has:

- **Waiting for you:** every tool call an agent is waiting to have approved ([ai/tools/approving.md](../../ai/tools/approving.md)), from any chat or run, with its answers, when it's denied if nobody answers, and **Go to Chat** or **Show Workflow**. These switch to a workspace showing it (or one with a Chat or Node Editor) and show it there.
- **Running:** each run in progress, in more detail than the status bar: what started it, the node running now and its message, the node's and the run's progress, nodes done and cached, the time so far, and Stop.
- **Run queue:** the same list as the node editor's queue pop-over, with Run Next, Stop and Clear Finished.
- **Recent:** the last 50 toasts, newest first, with their times, and Clear.
  - Toasts one after another that say the same (the same kind and message) show as one row with a count badge and the latest time, as Info folds repeats ([info.md](../info.md#repeats)). Its chevron opens it to each time.
  - They're kept for the browser tab's session, so a reload keeps them.
  - While the pop-up is open, new toasts are listed here instead of popping up over it.

### Questions are hard to miss

An agent's question shows in several places at once, and answering it in any of them answers it everywhere:

- **its chat**, above the message box, until it's answered ([chat/composer.md](../chat/composer.md));
- **a toast**, "Writer wants to use Save Text", with **Review**, which opens System Notifications. There's none when its chat is on screen already;
- **the status bar**, pulsing "1 waiting";
- **a pulsing mark** on whatever shows where it's asked: the tab of each other workspace showing its chat or workflow, the chat's row in the Chats list ("waiting for you"), the node asking (an Agent node, or a group with one inside) in a node editor showing a run of its workflow, and the node editor's queue button. The node's mark opens System Notifications.

The pulses are steady for those who ask their system for less motion.

### Outcomes are seen from anywhere

(`outcomes.svelte.ts`)

- **Marks on tabs.** When a run you asked for (from a node editor, a chat or a task) finishes or fails, the tab of each other workspace showing its workflow or its chat gets a mark: green for finished, red for failed. It pulses a few times as it arrives and stays until that workspace is opened. The tab's tooltip names what finished or failed.
- **Replies.** An agent's reply arriving in a chat that isn't on screen also gets a toast under the tray, "Writer replied in “Plans”", with **Go to Chat**, and is listed in [the tray](tray.md).
- **Automations' runs** say so as their Notify setting asks ([automation/automations.md](../../automation/automations.md#runs)). Dashboards' and widgets' data runs aren't marked.

### Desktop notifications

Desktop notifications are off until turned on in Preferences › Interface › Notifications, which asks for the browser's permission (and they stay off without it). They're the system's own notifications, through the browser, for:

- a question;
- a reply;
- a run you asked for that finished or failed;
- what an automation asks to be told;
- and the tray's notifications.

They're shown only while JIG isn't the window in front and Do Not Disturb isn't on (a question is shown anyway). Clicking one brings JIG forward and shows where it happened.

## Playing media

What a workflow's Play Media plays ([operations/window.md](../../architecture/operations/window.md#play-media)) shows on the right while it plays: *Playing “brief.wav”*, or *Getting “brief.wav” ready… 40%* while its proxy is made. A click stops it. One plays at a time: the next takes its place. It plays under the master volume, so the tray's speaker turns it down; Mute stops it starting, with a toast saying so, and silences it while it plays. It goes when it ends. A reply read aloud plays apart from it. Starting [dictation](#dictation) or a voice note stops it, as the microphone would hear it. On a phone, which has no status bar, the same line is a bar above the tab bar ([phone.md](phone.md#how-its-laid-out)).

The code is `app/playing-media.svelte.ts`, the window's one player of Media, an `<audio>` element, which plays a video's file as its sound alone.

## Dictation

Dictation writes what you say into a text field. It runs through Whisper on JIG's image runtime ([ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#transcribing)), by the **Speech** model of Preferences › AI › Default Models, a Whisper file in `speech_models/`.

- **Starting it.** **Ctrl+Shift+Space**, or Edit › Dictate (so the command palette too), starts and stops it in the field with the caret, or the one that had it last. That can be a text area, a one-line text field, or a CodeMirror text (the Text Editor's); not a search or a picker's field, nor a password.
- **Microphone buttons.** Where long text is written there's a microphone button too: the Chat's composer ([chat/composer.md](../chat/composer.md#dictation)), the Text Editor's header, and a task's and a contact's notes while they're edited. Pressing one doesn't take the caret from its field.
- **While you speak:**
  - The browser records the microphone and makes it 16 kHz mono. Every four seconds or so it sends a piece to `POST /api/speech/dictate`, cut at its quietest place in the last second so a word is seldom split.
  - Its words go where the caret was, in place of what was selected, as they come back, one request at a time; what's said meanwhile waits for the next.
  - A piece that's only silence isn't sent, as Whisper hears words in silence. The first piece's language is used for the rest.
  - The field takes no typing meanwhile. The status bar shows *Dictating* and the time, and a click there stops it, as does the field's button, red with the time.
- **When you stop,** the whole recording is heard once more, its language told afresh, and its words replace the pieces', settled, with the caret after them.
  - They're one step of the field's own undo (the browser's in a text field, CodeMirror's in a text), so Ctrl+Z there takes them out. The pieces never were steps.
  - If hearing it again fails, the pieces' words stay.
- **Stopping on its own.** A recording stops itself at 15 minutes. If its field closes, or its text there is changed, it stops where it is. Starting dictation stops a reply being [read aloud](../chat/composer.md#reading-aloud) and [Media a workflow plays](#playing-media).
- **What it needs:**
  - a secure page, `localhost` or HTTPS, as browsers give the microphone to no other. Elsewhere it says so rather than recording;
  - a speech model chosen, or it says where to choose one, before recording;
  - and the image runtime installed, as Transcribe Audio needs.
- **The code.** One dictation for the window (`app/dictating.svelte.ts`: the field and how it's written), its recording (`app/dictation.svelte.ts`) and sound (`app/dictation-audio.ts`), and the button (`app/DictateButton.svelte`). Dictation is Transcribe Audio's work (`media.transcribe_audio`), given Load Speech Model with Default Models' `speech`. The endpoint is a thin adapter over the same operation (`dictate`, `operations/speech.py`).
