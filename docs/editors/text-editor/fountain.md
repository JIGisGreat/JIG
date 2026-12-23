# Fountain screenplays

> Status: **Implemented.**

A `.fountain` text is a screenplay in [Fountain](https://fountain.io/syntax): plain text that reads as a script. This page covers how the Text Editor shows a script, how it's read, how it's paged as printed, its scene numbers, and completing names and headings as they're typed.

## How a script is shown and read

A script has [Markdown's modes](editing.md#markdowns-modes), picked as Markdown's are, Ctrl+E too:

- **Source:** highlighted, each line coloured as its element: scene headings, characters (their extension apart), dialogue, parentheticals, transitions and the rest.
  - The marks that force an element are dimmed, and a scene's number is set apart.
  - Emphasis is drawn.
  - Notes, the boneyard and synopses are dimmed as comments.
- **Live Preview:** laid out as the page has it, as Beat and Highland lay a script out while it's typed, in Courier Prime and 60 characters wide.
  - A character's name is 22 characters in, a parenthetical 16, dialogue and lyrics 10, each as wide as printed. Transitions are to the right, and centred text is centred.
  - Scene headings are bold, and notes and the boneyard dimmed.
  - The marks that force an element (`.`, `@`, `!`, `>`, `~`) and those at its end (`^`, `<`) are hidden unless the cursor is on their line. Emphasis's marks are hidden unless the cursor is in what they style, as Markdown's are. Sections' and synopses' marks stay, dimmed, since they aren't printed.
  - Typing and scrolling take a frame each in 230 KB, as in Source.
- **Reading:** the script's [pages](#pages) as printed, on sheets of US Letter as wide as the area allows: the title page first, then each page with its number, in Courier Prime.
  - It follows what's typed in another area once typing pauses, as Markdown's does.
  - Only the pages near the view are drawn, so a 175-page script shows in a quarter of a second, most of it the engine's paging.

**As a PDF:** Make PDF From Fountain makes a script into the pages Reading shows, on Letter or A4, its scenes numbered if its Number Scenes is on. Convert Document makes a `.fountain` file's PDF on Letter ([nodes/documents/pdfs.md](../../nodes/documents/pdfs.md#making-pdfs)).

**Who reads a script.** The engine reads a script (`documents/fountain.py`) for its [pages](#pages), which Reading and the PDF page from, so they break on the same lines. The editor reads the lines in view itself (`src/lib/editors/text/fountain.ts`), from the empty line before them to the one after, since only the boneyard reaches past one. So typing in a long script is as quick as in any text: a frame a key in 230 KB. The two readers are held to each other by cases both test suites read (`fountain-cases.json` beside it).

**How a script is read:**

- **Title page:** `Key: value` lines at the very top, up to the first blank line. A value can be on lines of its own, indented by three spaces or a tab (two authors, an address). Every key is kept. A script that opens on capitals with nothing after the colon (FADE IN:) has no title page.
- **Scene headings:** a line after a blank line, starting INT, EXT, EST, INT./EXT, INT/EXT or I/E and a period or space. A `.` forces one (not `..`, an ellipsis). A number between `#`s ends it (`#1A#`).
- **Characters:** a line in capitals after a blank line and before one that isn't blank, with an extension after it in brackets (`(V.O.)`). `@` forces one in any case (`@McCLANE`), and `^` at its end makes it the second of dual dialogue.
- **Dialogue:** the lines after a character until a blank line; a line of two spaces keeps it going. A line in brackets is a **parenthetical**. **Lyrics** start with `~`.
- **Transitions:** a line in capitals ending in TO: with blank lines around it, or forced by `>`. **Centred text** has `>` and `<` around it.
- **Sections** (`#`, `##`…), **synopses** (`=`) and **page breaks** (`===`).
- **Action:** everything else, its line breaks and leading spaces kept, a tab as four. `!` forces it.
- **Emphasis:** `*italic*`, `**bold**`, `***both***` and `_underline_`, within a line. A mark opens before text and closes after it; `\` escapes one.
- **Notes** (`[[…]]`, not past an empty line) and the **boneyard** (`/*…*/`) are left out. A line with nothing else on it is dropped, so a note between a character and their dialogue doesn't part them.

Two things the spec leaves open are settled as people type:

- A scene heading needs no blank line after it, since a synopsis or action often follows at once.
- An underscore inside a word (`snake_case`) is text, as in Markdown.

## Pages

The engine pages a script as printed (`documents/fountain_pages.py`), and Reading and the PDF draw those pages. `POST /api/documents/screenplay` gives the pages, the title page and how many there are.

A page is 12-point Courier on US Letter: ten characters an inch and six lines, 55 lines a page, the first page unnumbered. A PDF on A4 keeps the margins in inches, as screenwriting programs do, so a page holds 59 lines. Each line's pieces are placed by column from the left margin, 1.5 inches in, so whatever draws them only puts each where it says.

- **Where elements go,** in characters from the margin:
  - action, scene headings and centred text: 60 wide;
  - characters: at 22;
  - parentheticals: at 16, and 25 wide;
  - dialogue and lyrics: at 10, and 35 wide;
  - transitions: to the right.

  A scene's number is in both margins. Dual dialogue is two columns of 29, side by side. Sections, synopses, notes and the boneyard aren't printed. A tab counts as four spaces.
- **The title page:** Title, Credit, Author and Source centred; Contact and Notes at the bottom left; Draft date, Revision and Copyright at the bottom right.
- **Where a page breaks:**
  - There's a blank line between elements, and none at the top of a page.
  - Action splits with at least two lines on each page, or moves whole.
  - A scene heading is never last on a page, and two headings in a row are never parted.
  - Dialogue splits with the name and at least two lines before the break, with (MORE) under them, and the name with (CONT'D) over the rest. A parenthetical goes with the line after it.
  - Dual dialogue moves whole.
  - `===` starts a new page.

A 120-page script (106 KB) is parsed and paged in about 60 ms.

## Scene numbers

**Number Scenes**, in View, numbers every scene of a script in Reading, in both margins beside its heading as a script prints them. It also puts each number before its scene in the [outline](editing.md#outline).

It's a [view option](../window/toolbar-and-sidebar.md#view-options), off unless the area or Preferences turns it on. Make PDF's **Number Scenes** numbers the PDF's scenes the same way, with the same code (`scene_numbers` in `documents/fountain.py`, the editor's `sceneNumbers` held to it by `fountain-cases.json`).

- **A number written** on a heading, `INT. HOUSE - DAY #1A#`, is kept, and shown with Number Scenes off too, as the spec has it.
- **The others** are counted on from the last number before them, from its leading digits. After `#1A#` comes 2. A number with no digits (`#X#`) leaves the count where it was.

## Completion

While a script is typed, in Source or Live Preview, the names and headings it already has are offered in a list under the cursor.

- **Tab** takes the one chosen. Up and Down choose, and Esc closes the list.
- Enter is left to start a new line, since a name or a heading is often typed whole.
- With no list showing, Tab indents, or after Esc moves focus, as in any text.

What's offered:

- **A character's name,** on a line in capitals after a blank one, or one forced with `@` in any case. Not once a bracket starts its extension.
- **A scene heading's parts,** on a line starting INT, EXT, EST, I/E or `.`. First its prefix (INT., EXT., INT./EXT., I/E.). Once a space follows it, the location. After ` - `, the time of day: DAY, NIGHT, CONTINUOUS, LATER, MORNING, EVENING, MOMENTS LATER, and any other the script uses.
- **The order:** those the script uses most first, then the one used last. Only those that start with what's typed, in any case, are offered, and not one typed whole.
- **Off the keystroke:** the words are read from the whole script (`fountain-words.ts`) when it's shown, and again once typing pauses. So a key costs only a look at its line. A 120-page script's words are read in about 10 ms.
