# PDFs, videos, 3D files and voice notes

> Status: Implemented.

Some files are drawn in the File Browser rather than shown by an icon: a PDF by its first page, a video by one of its frames, a 3D file as the 3D Viewer draws it. This page covers how each is drawn and where it opens, then recording voice notes into the browser.

## PDFs

A PDF is seen in the File Browser two ways, drawn small by the engine (PDFium, as [Render PDF Page](../../nodes/documents/pdfs.md#reading-pdfs) draws, `GET /api/files/pdf/page`):

- its first page as its thumbnail;
- in the sidebar, with its pages, title and author.

A PDF that needs a password has its icon as its thumbnail, and its sidebar says it needs one.

Opened (double-click, Enter, or the sidebar's View or picture, which a DOCX, ODT, RTF or EPUB's sidebar offers too), it's shown in a Document Viewer ([document-viewer.md](../document-viewer.md)). That's in an area beside the File Browser or in place of one, as Preferences › Open Editors says.

## Videos

A video's thumbnail is one of its frames, a tenth of the way in (at most a minute), so it's past a fade from black. It's drawn small by FFmpeg (`GET /api/media/thumbnail`) and turned as the file says.

- **Not kept by the engine,** as a PDF's page isn't: the editor puts the file's time and size in its address, so the browser keeps it until the file changes.
- **No frame:** a file with sound alone, or one FFmpeg can't read, has its icon.
- **Opened,** a video plays in a Media Player ([video-player.md](../video-player.md)).

## 3D files

A glTF, GLB, OBJ or USD file's thumbnail is drawn by the 3D Viewer's renderer ([3d-viewer.md](../3d-viewer.md)): Solid, in its materials' colours under the viewer's studio light, framed from the angle a new 3D Viewer starts at, with a clear background.

- **One at a time.** Thumbnails are drawn one at a time, by one renderer the page keeps, and three.js loads with the first.
- **Kept by the engine.** Each is sent to the engine (`PUT /api/geometry/thumbnail`), which keeps it in its cache for the file as it is, and sweeps it after an hour unused, as it sweeps a strip's frames. The editor puts the file's time and size in its address, so the browser keeps its copy until the file changes.
- **Until it's there,** the file has its icon. It keeps its icon for good when it can't be drawn: a file the engine can't read, one over 100 MB, or a page without WebGPU or WebGL 2.

Opened (double-click, Enter, the sidebar's picture or Open in 3D Viewer, or the command palette), it's shown in a 3D Viewer, as Preferences › Open Editors says.

## Voice notes

A voice note is something said, kept as a file with its words beside it.

- **Starting and stopping.** The header's microphone, or **Record Voice Note** in the right-click menu on empty space, starts recording into the folder shown. **Edit › Record Voice Note** (and so the [command palette](../window/commands.md#command-palette)) and the status bar's **Voice Notes** button ([window/status-bar.md](../window/status-bar.md)) record into **Voice Notes** in the files folder, made the first time. The button or the menu item again, or the status bar's *Voice note* and its time, stops it and saves it. Recording stops itself after an hour.
- **Seen as it records:** a pop-up over the status bar's *Voice note*, pointing at it, shows:
  - its time, a Stop button and the folder;
  - the microphone's last few seconds, drawn as a [waveform](../sequencer.md#waveforms) is;
  - its words as they're heard. Those come as [dictation](../window/status-bar.md#dictation)'s do, a piece of a few seconds at a time sent to `POST /api/speech/dictate`. They're only to see: the saved words are heard from the whole recording. If a piece can't be heard, the pop-up says so and recording goes on.

  Its **Hide** leaves the status bar's.
- **What's saved:** the browser records the microphone compressed and sends it whole to `POST /api/speech/note`. The engine saves it with Save Media as an M4A named for when it was made, `Voice note 2026-11-23 14.05.m4a`, numbered (`… 14.05 2`) when that name or its transcript's is taken. Then the **Speech** model of Preferences › AI › Default Models (a Whisper, as [dictation](../window/status-bar.md#dictation) uses) hears it, and its words are saved beside it, `Voice note 2026-11-23 14.05.txt`. If they can't be heard, the sound is kept and the message says so.
- **One microphone:** starting a voice note stops dictation (its words settled) and a reply [read aloud](../chat/composer.md#reading-aloud). Starting dictation stops and saves a voice note. Like dictation, it needs a secure page, localhost or HTTPS.
- **As nodes:** Save Media, Transcribe Audio and Save Text do the same with a recording already on disk. The recording itself comes from the browser, which a run doesn't have. The operation is `save_voice_note` (`operations/speech.py`), the editor's side `app/voice-note.svelte.ts` and its pop-up `app/VoiceNotePopup.svelte`.
