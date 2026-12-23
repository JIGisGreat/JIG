# Text Editor

> Status: **Implemented** for text files. **Planned:** the node editor's long text widgets using the CodeEditor.

The Text Editor is Blender's Text Editor: it edits text files. It's built on a **CodeEditor** design-system component (`src/lib/components/CodeEditor.svelte`, CodeMirror 6), which other editors use too.

Any text file opens here. A skill's instructions are its `SKILL.md`, and a prompt is a Markdown file, so both open here like any file ([ai/prompts.md](../../ai/prompts.md)). Their own editors are the Skills editor and the Prompts editor ([prompts.md](../prompts.md)).

Two kinds of text get more than highlighting:

- **Markdown** is shown in Obsidian's three modes: Source, Live Preview and Reading. Its headings are its [outline](editing.md#outline), in the toolbar. A Markdown can be [saved as a Word or LibreOffice document](files.md#save-as-document), back into the one it was made from or as a new one.
- **[Fountain](fountain.md) screenplays** are highlighted, laid out as they're typed, and read as their printed pages, with their scenes numbered if asked. They're made into PDFs of the same pages. Tab completes a character's name or a scene heading the script already has, and a script's scenes are its outline.

## Its pages

- [Editing a text](editing.md): the editor's header, body, toolbar and sidebar, Markdown's modes and Live Preview's blocks, the outline, and the CodeEditor component.
- [Fountain screenplays](fountain.md): how a script is read and laid out, its printed pages, scene numbers, and completing names and headings.
- [Files, encodings and documents](files.md): open texts and changes made elsewhere, encodings, saving a Markdown as a document, and the nodes.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Where texts live | Inside the .blend file, optionally linked to a file | Always files on disk | JIG has no project file; workflows are separate documents |
| A text's file deleted | The text stays, and Blender offers to make it internal | It closes, unless it has unsaved changes | A text is its file: there's nowhere else to keep it |
| Markdown | Plain text | Obsidian's Source, Live Preview and Reading, with Ctrl+E | Prompts, skills and notes are Markdown; seeing them formatted is how they're written and checked, and Obsidian is the editor people know for it |
| Saving | Alt+S | Ctrl+S too | Ctrl+S is the save key everywhere else in JIG, and the node editor's Ctrl+S stays out of a Text Editor |
| Save as Document | No such thing | A Markdown written as a DOCX or ODT, or back into the document it was made from | Documents are edited as Markdown, which agents and workflows read and write, and kept in their own styles |
| Outline | None | The text's headings or a script's scenes in the toolbar | A long Markdown or a script is found in by its headings, as Obsidian's Outline and screenwriting programs' scene lists do |
| Completion | Ctrl+Space completes a Python word from the text | A script's names and headings listed as they're typed, Tab taking one | A screenplay repeats its characters' names and places on every page, and screenwriting programs complete them as they're typed |
| Encodings | UTF-8 only | Detected on reading and kept on saving, with Reopen and Save with Encoding (VS Code's) | Texts are files on disk that other programs wrote, so they come in other encodings |
