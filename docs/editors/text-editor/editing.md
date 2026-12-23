# Editing a text

> Status: **Implemented.**

This page covers the Text Editor itself: what's in its header, body, toolbar and sidebar, how texts are opened, Markdown's three modes, the outline in the toolbar, and the `CodeEditor` component the body is built on.

## Layout

- **Header**, from the left:
  - **Text** menu: New (Alt+N), Open… (Alt+O), Reload, Reopen with Encoding, Save (Ctrl+S or Alt+S), Save As… (Shift+Ctrl+Alt+S), Save with Encoding, [Save as Document…](files.md#save-as-document), Close.
  - **View** menu: Outline, Sidebar, Keep This Text Here, Line Numbers, Word Wrap, Markdown's [modes](#markdowns-modes), Fountain's too, and [Number Scenes](fountain.md#scene-numbers). These are [view options](../window/toolbar-and-sidebar.md#view-options), which follow Preferences unless the area sets its own.
  - **In the middle**, the [selector](../window/area-header.md#the-data-block-selector): Blender's text browser ([window/area-header.md](../window/area-header.md#browsers): New Text, Recent for the last opened, and the open texts by name, unsaved ones marked). Then the text's name, with a dot for unsaved changes; it's read-only, since it's its file's name. Then Save, New, Open and Close, and the pin, **Keep This Text Here**.
  - **On the right:** a Markdown text's or Fountain script's mode (Source, Live Preview, Reading); the text's [encoding](files.md#encodings) (UTF-8, Windows-1252…), which opens Reopen and Save with Encoding; the microphone, for [dictating](../window/status-bar.md#dictation) into the text at the caret (not in Reading); and the toolbar's and sidebar's toggles.
- **Body:** the CodeEditor, with:
  - line numbers and folding;
  - highlighting by the file's extension: Markdown, JSON, Python, JavaScript and TypeScript with JSX, HTML and Svelte, CSS, YAML, TOML, shell, SQL and SurrealQL, and [Fountain](fountain.md);
  - bracket matching;
  - multiple cursors (Alt+click) and column selection (Shift+Alt+drag), as in VS Code, which leaves Ctrl+click to links;
  - find and replace (Ctrl+F), with the next found by Ctrl+G, since F3 opens the [command palette](../window/commands.md#command-palette);
  - its own undo. Ctrl+Z inside the text undoes typing, not the window's history, as text fields do ([window/saving-and-undo.md](../window/saving-and-undo.md#undo)).
- **Toolbar (T):** the text's [outline](#outline).
- **Sidebar (N):** the text's name, path, size, date modified, encoding, and lines, words and characters, with Show in File Browser. A Fountain script also shows its pages, as [printed](fountain.md#pages), and once it has one, its running time, about a minute a page.
- **Opening:**
  - Open shows the file dialog ([file-browser/file-dialog.md](../file-browser/file-dialog.md)) with only text files listed, in the shown text's folder. A file is text by its extension, or, for one no table knows (a code file such as `.surql`, `.rs` or `.go`), by its first kilobyte: UTF-8 with no NUL byte, which the engine reads only for the files that need it (a listing doesn't, so a folder of a thousand such files is one read of names; the dialog asks about those it shows, and opening or selecting a file asks about it). A file without an extension is listed too (README, Makefile); the engine refuses any that turns out not to be text.
  - Double-clicking a text file in a File Browser opens it in the Text Editor used last ([file-browser/browsing.md](../file-browser/browsing.md#layout)). It passes over one kept on another text by **Keep This Text Here** (the pin, or View). Opening a skill's SKILL.md or a prompt's file works the same way.
  - Dragging files from a File Browser onto a Text Editor opens them there, showing the first. Files that aren't text are left, with a message.
  - A new Text Editor area shows the open text: the one in the Text Editor used last, else the one opened last, as a new Terminal area shows the session there is. Close leaves an area empty.
- **New texts** are named Text, Text.001, … as in Blender. Save asks where to put them in the file dialog, as Save As does.

## Markdown's modes

A Markdown text (`.md`, `.markdown`) is shown in one of Obsidian's three modes, picked in View or the header. Ctrl+E goes between Reading and the editing mode the area was in last, as in Obsidian.

The mode is the area's `markdown` view option. So it follows Preferences (Live Preview unless changed there) until the area picks one. Other texts are always shown as they are. Markdown is GitHub's: tables, strikethrough and task lists are read as Markdown in every mode.

- **Source:** the Markdown as it is, highlighted, in the code font.
- **Live Preview:** formatting shown in place while editing, in the text font.
  - It's laid out as Reading is: a centred column as wide as a page reads well, with the same room round it, and the line numbers left at the area's edge.
  - Emphasis, strong, strikethrough, inline code, headings and links are drawn as they look. Their marks (`**`, `` ` ``, `# `, `[`, `](…)`) are hidden unless the cursor is in them, as Obsidian's are. A quote's `>` is hidden unless the cursor is on its line. The cursor steps over a hidden mark rather than into it.
  - Ctrl+click on a link to the web opens it in a new tab.
  - [Blocks](#live-previews-blocks) are drawn too.
  - Only what's on screen is worked out, so typing in a long text stays as quick as in Source: 15 ms a key in 440 KB of lists, tables and charts.
- **Reading:** the text rendered and not editable, as chats and notes render Markdown (the design system's `Markdown`), at a readable line length.
  - It follows what's typed in another area showing the text once typing pauses for a moment, since drawing a long text again on every key would slow typing.
  - Going back to editing keeps the cursor and the text's undo history.

Two areas on the same text, one editing and one in Reading, show it rendered beside its Markdown.

**Pictures.** A picture's address that's a path is a file on the engine's machine, shown at once in Live Preview and Reading. A relative one (`images/cat.png`) is taken from the text's folder, as Obsidian and GitHub take it. A picture from the web waits for a click, as everywhere Markdown is shown ([Preferences](../preferences/interface.md) can allow its site).

### Live Preview's blocks

As in Obsidian, each block is drawn unless the cursor is in it. Then it's shown as Markdown to edit.

- **Lists:** a bullet is a dot, and a task's `[ ]` is a box that a click ticks, writing `[x]` in the text. These stay drawn while the cursor is on their line, so a list is typed without its marks appearing. Selecting one shows it.
- **Quotes** have a bar beside them, and **rules** (`---`) are a line.
- **Code blocks** are set apart in the code font, their fences hidden. They're highlighted in their language, in Source too (`py` or `python`, `js`, `ts`, `json`, `html`, `css`, `yaml`, `toml`, `sh`, `sql`, `md`).
- **Tables** and **[charts](../../graph/charts.md#in-markdown)** (a `chart` fence at the top level) are drawn as Reading draws them. Clicking a table, or Edit on either, shows its Markdown. A click on a chart is the chart's.
- **Pictures** are shown where they are.

## Outline

The toolbar (T, or its toggle in the header) is the **Outline** of the text shown, as Obsidian's Outline and a screenwriting program's scene navigator have it.

- **A Markdown text's headings,** each under the one before it that's higher: `#` to `######`, and those underlined with `===` or `---`. Headings in code blocks or the front matter aren't listed. A heading's words are shown as Reading shows them, with its links, emphasis and code marks gone.
- **A Fountain script's sections and scenes,** each scene under the section before it, with its number before its heading, read as the engine reads the script.
- **The tree** folds at an entry with others under it, by its arrow or the Right and Left keys. Up and Down move along it. Another kind of text has no outline, and says so.
- **Going to one:** a click, or Enter, puts the cursor at the start of its line, at the top of the view, in Source and Live Preview. In Reading it brings the heading, or the scene's printed line, to the top of the page.
- **The one being read** is marked and kept in sight in the toolbar. It's the one the cursor is under while the cursor is in view, and otherwise the one at the top of the view, followed as the text scrolls or the cursor moves. In Reading, it's the one at the top of the page. When it's folded away, the one it's under is marked.
- **Off the keystroke:** the outline is read when a text is shown and again once typing pauses, and only while the toolbar is open. So typing stays as quick as without it. 2,000 headings (210 KB) are read in about 3 ms, and a script of 1,500 scenes (160 KB) in about 13. Only the rows in view are drawn.

The Document Viewer has an outline too ([document-viewer.md](../document-viewer.md#outline)). It's drawn by the same design-system component, `Outline` (`components/outline.ts`, its tree worked out with a stack).

## CodeEditor

`CodeEditor` is a design-system component for any editable code or text. It takes:

- `value` (bindable);
- `language`: an extension or file name (`md`, `json`, `notes.py`); unknown ones are plain text;
- `readonly`, `line_numbers` and `wrap`;
- `live`: Markdown as [Live Preview](#markdowns-modes) (`markdown-live.ts`, its blocks `markdown-live-blocks.ts`);
- `resolve`: where Live Preview shows a picture from, as `Markdown`'s;
- `compact` and `aria_label`;
- `onsave` (Ctrl+S inside it) and `onchange`.

It fills its container, which must be positioned, and takes its colours from the design tokens. It keeps the value's line breaks: a Windows file's `\r\n` stays `\r\n`, and Enter types one; a file that mixes them keeps each as it is. It loads each language's grammar only when it's first used.
