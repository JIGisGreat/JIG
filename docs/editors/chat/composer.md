# The composer

> Status: **Implemented.** **Planned:** tool and thinking toggles in the composer.

The composer is where a message is written and sent, at the bottom of the [Chat editor](chat-editor.md). This page covers the composer itself, approving tool calls, inserting prompts, sending pictures and other files, dictating, and having replies read aloud.

## Composer

- **The card:** raised, at the bottom, as Open WebUI's. The text grows with what's written, up to a limit, then scrolls. It's kept with the area. Under it are:
  - **Attach**: [pictures](#pictures) and [files](#files);
  - the microphone: [dictation](#dictation);
  - the **agent selector**: its avatar and name. Choosing another changes the chat's agent, an undo step. Before there's a chat, it sets the agent the next one starts with. Edit Agent shows the agent in the Agents editor;
  - **Prompts**: types the `/` that lists them (below);
  - Send, which is Stop while a reply is written, as is Esc over the area or in the composer.

  Enter sends, and Shift+Enter makes a new line. Sending with no chat shown starts one.
- **Approvals:** a tool call that needs the user's approval stays just above the composer until it's answered, so the conversation can't scroll it away ([ai/tools/approving.md](../../ai/tools/approving.md)).
  - It offers Allow Once, Allow for This Chat, Always Allow and Deny, and says when it's denied if nobody answers.
  - The arguments the model left empty aren't listed.
  - It's in the window's [System Notifications](../window/status-bar.md#system-notifications) too. While the chat isn't on screen, its row in the Chats list says "waiting for you", and a toast offers Review.
- **Prompts:** typing `/` at the start of a word lists the prompts ([prompts.md](../prompts.md)) above the composer. They're narrowed by what's typed after it (their names, ids and tags), with their variables, and a warning mark on any whose template has a problem.
  - Up and Down move through the list, and Enter or Tab (or a click) picks one. Esc closes it until another `/` is typed, and a space ends it.
  - The list is the design system's `SuggestionList`, which the message box keeps the keys for.
  - **A prompt with no variables** goes into the message at once, in place of the `/…`.
  - **One with variables** opens a small form above the composer: a field per variable, starting at its default as in the Prompts editor's Try, and the text it makes, filled in by the engine as the values change. Enter or **Insert** puts that text in the message. Esc or Cancel leaves the message as it was. The pencil opens the prompt in the Prompts editor. The text is only put in the message, to read and change before sending; the values aren't kept.
  - **A prompt whose template has a problem** says what it is instead, and can't be inserted.

## Pictures

- **In the composer:** a picture can be pasted in, dropped on it from this computer, or attached. Attached means a file JIG has, or an image kept as a resource, picked in the file dialog. Dropped files that aren't pictures are left out, saying so.
  - It's kept in the engine's cache as it's added (`POST /api/images`, or `/api/images/load`, with `shown`). A TIFF or an EXR, which Chrome and Firefox don't show, is shown as a PNG of its first page or layer, turned as its EXIF says.
  - It's shown above the text, with a button to take it out, until it goes with the message, with or without text.
  - Meanwhile it's kept with the area, as the text is. While the area names it, the cache keeps it, over a reload too ([graph/images/image-values.md](../../graph/images/image-values.md#kept-while-used)). So a draft left a while still sends it.
- **In a message:** its pictures are shown above it, from the chat's own copy once the cache has let one go. A click opens one full size. Right-clicking one offers View Full Size, Open in Image Viewer, Copy Reference, Save As… and Keep as Resource, as a Preview's does ([graph/images/image-values.md](../../graph/images/image-values.md#preview)).
- **Editing a message** sends its pictures again. A model that can't see them fails the turn, saying so ([ai/models/replies-and-embeddings.md](../../ai/models/replies-and-embeddings.md#images-in-messages)).

## Files

Documents, spreadsheets and any other file go with a message too, for the agent to read with its tools (the Documents and Spreadsheets skills', [ai/skills/README.md](../../ai/skills/README.md)).

- **In the composer:**
  - A file that isn't a picture, pasted or dropped from this computer, is written into the files folder as it's added, under `Chat Attachments/` and the day (`PUT /api/files/raw`; a name that's taken is numbered). It's an ordinary file that outlives the chat ([DECISIONS.md](../../DECISIONS.md) 77).
  - A file JIG has, picked with Attach, is attached where it is. Attach's dialog shows every file; a picture picked goes as a picture.
  - Each is shown above the text as its icon and name, with a button to take it out, and kept with the area as the pictures are.
- **What the agent is given:** the message keeps the paths, from the files folder when the file's in it (`files`). The agent reads them after what was said, under "[Attached files, for your tools to read]", one a line, in that turn and in the history after (`operations/attachments.py`).
  - A path that isn't a file is refused. So is one in JIG's own files when a run or an agent attaches it, as its tools would refuse it ([sign-in/account.md](../../architecture/sign-in/account.md#operations)).
  - A message may be files alone. The chat's title is then their names.
  - Export as Markdown lists them under the message.
- **In a message:** they're shown under its pictures. A click opens one as the File Browser would: a text in a Text Editor, a spreadsheet in a Spreadsheet editor, a PDF in the viewer, and anything else shown in its folder. Right-clicking one offers Open, Show in File Browser and Copy Path. Editing a message sends its files again.
- **Send to Agent** takes **Files** too: a list of paths, or text with one per line.

## Dictation

The microphone in the composer dictates into the message, as [the window's dictation](../window/status-bar.md#dictation) does into any text field. The words go in where the caret was as you speak, and are settled when you stop, to read and change before sending. While it listens, Enter and Send wait. Dictation came first here, in the composer.

## Reading aloud

A reply can be read aloud, for hands-free chats with [dictation](#dictation). It's read by Phonon ([ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#speaking)), the **Voice** model of Preferences › AI › Default Models. It's read in its agent's **Voice**, one of Speak Text's 37, set in the Agents editor's Chat section ([agents.md](../agents.md#body)); Easton unless set.

- **Read Aloud**, a speaker under a reply beside Copy, reads it, and becomes Stop while it does.
- **Read Replies Aloud**, a speaker in the header and in the View menu, kept with the area, reads each reply that area sees written, as soon as it's saved. A reply that failed isn't read.
- **What's read** is what the reply says (`app/spoken-text.ts`):
  - its Markdown's marks, code blocks, pictures, web addresses and widgets are left out;
  - headings and list items end as sentences;
  - a table is read a row at a time.
- **How it's spoken:** the text is cut at sentences' ends into pieces, the first short and the rest at most 600 characters. Each is said by `POST /api/speech/speak` as a WAV and played in turn, with the next asked for while one plays. So the voice starts within a moment of a long reply.
- **One voice for the window** (`app/reading.svelte.ts`): reading another reply stops the one before. The status bar shows *Reading aloud*, which a click stops. Dictating stops it, so the microphone doesn't hear it. Without a voice model, it says where to choose one.
- **The code:** reading aloud is Speak Text's work (`media.speak_text`), given Load Speech Model with Default Models' `voice`. The endpoint is a thin adapter over the same operation (`read_aloud`, `operations/speech.py`). The WAV is kept in the cache's `spoken/` and swept an hour later, as Speak Text's is.
