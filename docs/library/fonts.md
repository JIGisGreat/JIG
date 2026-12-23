# Fonts

> Status: **Implemented**. Font files added to JIG, for [themes](themes.md) to draw with, in the window, Present and the print page.

A theme's font families are lists of names, tried in order ([themes.md](themes.md#tokens)). A name the browser knows, such as a font installed on the computer, draws at once. **A font added to JIG** draws everywhere JIG does, on any computer that opens it, and goes with a theme that's shared. Blender takes its interface's font as a file too, in Preferences › Interface › Text Rendering.

## Fonts as assets

Fonts are assets of their own kind, `font` ([assets.md](assets.md#kinds)). Like a theme, a font is always an asset, and its metadata is its own fields. A font is a **family**: its document in `data/fonts/<id>.json`, key `font:<id>`, and its files in `data/fonts/<id>/`, one for each weight and style, as an agent keeps its pictures beside it.

- **Its name is its family's**, as a theme names it: Aileron, Inter Display. Renaming it renames the family the themes see, so a theme naming the old name falls back to its next font. A name keeps to what CSS takes quoted: no quotes, braces, brackets, colons, semicolons or slashes. A name that's taken gets ".001".
- **Its files** are TrueType, OpenType, WOFF or WOFF2, up to 40 MB each and 40 to a font. Each is read for its weight (a range, "100 900", for a variable font's), whether it's italic, and its style's name, as its file gives them. A WOFF2 file's tables are compressed, so its weight and slant are read from its style's name instead (Bold Italic).
- **Its metadata** starts from its first file: its designer (or maker) as the author, its licence (OFL-1.1, Apache-2.0, or the licence's address or words), and its copyright. Preferences' asset defaults aren't used, since a font is seldom the user's own work.

## Adding fonts

A file is added to **its family's font**: the font named as the file's family is, made if there's none. So a family's other weights and styles, added one after another, join it.

- **A file of the same weight and style** as one the font has, or of the same name, replaces it.
- **A file goes to another font** only when one's given: the sidebar's Add File…, the Resource menu's Add Font File…, or Add Font's Font.

A file that isn't a font JIG can read, or isn't one of the four kinds, is refused, naming it. Removing a font's last file leaves the font, to be given others. Deleting a font deletes its files.

## Where they're used

The window draws with every font added. Each file gets an `@font-face` rule, its family the font's name, put on the page as a style sheet of its own (`fonts.svelte.ts`'s `applyFonts`, `font-faces.ts`, tested).

- **Loaded only where used.** A browser downloads a face only for text drawn in it, so a font is loaded where a theme uses it and nowhere else.
- **Present and print.** Present's presenter window takes the window's style sheets, these among them. The print page puts them on its own page and waits for them before it's printed ([editors/layout-editor/running-and-rendering.md](../editors/layout-editor/running-and-rendering.md#rendering)).
- **Served** at `/api/fonts/{id}/files/{name}`, and asked for again each time it's used, since a file can be replaced under the same name.

In the [Theme Editor](../editors/theme-editor.md#the-sidebar), a font family's field has a menu of the fonts added. Picking one puts it first, and keeps the names after it as fallbacks.

## In the Resource Manager

**New › Add Font…** picks a font file in the file dialog. Font files dropped from this computer on the resources are added too. Each goes to its family's font, and new fonts go in the catalogue shown ([editors/resource-manager.md](../editors/resource-manager.md)). A font is renamed, filed, described and deleted as the other kinds are, each an undo step. Undoing a delete adds its files again, which the editor keeps until then.

Its sidebar lists its **Files**, each drawn in its own face, with its file's name and a button that removes it, and **Add File…** for another. Its users are the themes that name it.

## Shared

A package carries a font with its files (`fonts/<id>.json` and `fonts/<id>/`). A theme that's exported takes the fonts it names with it, found by their names rather than a key ([sharing/exporting.md](sharing/exporting.md#links-and-dependencies)).

- **Keep Both:** a font kept beside one here is named "Aileron.001", as other copies are. The themes in the package name it so, while those here keep the font here.
- **A backup** carries every font.

### Nodes

Everything the Resource Manager does to fonts, a node does, through the same operations (`operations/fonts.py`, [architecture/operations/README.md](../architecture/operations/README.md)), in *Dashboards › Fonts*:

| Node | Endpoint | What it does |
|---|---|---|
| List Fonts | `GET /api/fonts` | Every font, by name, each with its files |
| Get Font | `GET /api/fonts/{id}` | One font |
| Add Font | `POST /api/fonts` | A font file on disk added to Font, or its family's font, made if there's none |
| Update Font | `PATCH /api/fonts/{id}` | Its name and metadata |
| Remove Font File | `DELETE /api/fonts/{id}/files/{name}` | One of its files; the font stays |
| Delete Font | `DELETE /api/fonts/{id}` | A font and its files |

A file dropped from this computer comes through `POST /api/fonts/upload`, its bytes in the body. That has no node: a run has no file from the user's computer, and Add Font adds one that's on disk.
