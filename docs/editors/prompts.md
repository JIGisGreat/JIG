# Prompts

> Status: **Implemented** (`src/lib/editors/prompts/PromptsEditor.svelte`, editor type id `prompts`). An editor for prompts ([ai/prompts.md](../ai/prompts.md)), laid out like the Skills editor ([skills.md](skills.md)). A prompt is shown here by the Resource Manager's Open, by Open in the banner inside a linked prompt, and by the pencil in a chat's prompt form. Prompts are used in workflows ([ai/prompts.md](../ai/prompts.md)) and with `/` in a chat ([chat/composer.md](chat/composer.md)).

The Prompts editor follows **Open WebUI's Workspace**, whose Prompts are inserted in a chat with `/`, as the Agents editor does ([agents.md](agents.md#departures-from-open-webui)).

## Header

- **On the left:** the Prompt and View menus.
- **In the middle:** the [selector](window/area-header.md#the-data-block-selector). Its browser lists every prompt ([window/area-header.md](window/area-header.md#browsers): New Prompt, Recent for the last saved, All by catalogue), a second way to switch beside the list. Then the prompt's name, which you edit to rename it, with a dot while there are unsaved changes; then **Save** and New.
- **On the right:** the list and sidebar toggles.

## List (T)

The list shows every prompt: its name and its description, or its variables when it has no description. A warning mark shows when its template has a problem. At the top are a search field, New Folder and New Prompt. Prompts are filed in **folders**, which are catalogues ([library/assets.md](../library/assets.md#folders)). Click a prompt to edit it; Up and Down move through the list.

Right-click a prompt, or use the Prompt menu, for:

- **Duplicate:** copies its front matter and template, named `.001` as in Blender.
- **Open in Text Editor:** its Markdown file, front matter and all.
- **Export…:** its file as last saved, named after it, to a place picked in the file dialog ([library/sharing/exporting.md](../library/sharing/exporting.md#a-single-prompt)).
- **Move to Folder**.
- **Add to** and **Remove from:** a project or collection ([library/projects.md](../library/projects.md#collections)).
- **Delete** (X): asks first, and can't be undone, since it deletes the file. Workflows that use the prompt keep its sockets until it's back or made local.

## Saving

A prompt is a document, saved by hand ([window/saving-and-undo.md](window/saving-and-undo.md#saving)). Changing its name, description, template, variables or sidebar fields changes a draft. The draft is kept for the session, so choosing another prompt keeps the changes.

- **Save** (`Ctrl+S`, or Save next to its name in the header) or Auto Save writes it.
- The Prompt menu's **Revert** drops the changes.
- A prompt with unsaved changes has a dot in the list and inside its name in the header, and its workspace's tab is marked.
- A change made elsewhere (the Text Editor, a node) shows here while there's nothing unsaved. Otherwise saving replaces it.
- Try fills in the saved prompt, and says so while there are unsaved changes.

## Body

The body is a page-wide form, with labels above the fields ([window/forms.md](window/forms.md#forms)).

- **Name** and **Description:** from the file's front matter. Each change is an undo step of the draft.
- **Template:** the rest of the file, in the design system's `CodeEditor` (Markdown, wrapped). Typing becomes one undo step once it settles. Ctrl+Z while typing in it undoes typing, as in any text field.
- **A problem with the template** shows above it as it's typed, before it's saved: a lone brace, or a JSON example such as `{"a": 1}`, which reads as a placeholder. The editor reads the template, saved or being edited, as the engine does, and says what it finds in JIG's own words. **Escape Braces** doubles every brace that isn't part of a placeholder, so the text reads as written. Placeholders and braces already doubled are left alone.
- **Variables:** each one's name, type, default and description (its socket's tooltip). The types are Format String's: text, number, integer, boolean, JSON, any.
  - Variables found only in the template are listed after the declared ones, as text with no default. Changing one declares it.
  - A declared variable the template doesn't use says so.
  - **Add** declares a new one. × stops declaring one; it stays a text variable while the template uses it.
  - **Renaming** a variable renames its placeholders in the template too. It keeps its socket id, so links to it in workflows keep working.
  - Changing a type clears the default. Each change is an undo step.
- **Try:** a field per variable, and the saved prompt filled in from them. Numbers and switches start at the default; text fields show it as a placeholder.
  - The result is rendered as Markdown (View › Render Markdown, on by default). Off shows the text as the model gets it.
  - It has Copy (the text itself) and its size in tokens.
  - It fills again as the values or the prompt change. The values are only for trying and aren't saved.

## Sidebar (N)

- **Catalogue**, **Tags**, **Author**, **Licence** and **Copyright:** the asset metadata, kept in its front matter. A prompt is always an asset, so a new one starts with the [defaults](../library/assets.md#defaults).
- **Size:** its template as it's edited, roughly in tokens (about four characters each), before its variables are filled in; No template yet while it's empty.
- **Used by:** the saved workflows that link it, and the agents whose system prompt it is ([agents.md](agents.md#body)). Click a workflow to open it in a node editor, or an agent to show it in the Agents editor.
- **File:** where it's saved, and File to open it in a Text Editor.

## Nodes

The prompt nodes ([ai/prompts.md](../ai/prompts.md#nodes)) are **Fill Prompt**, List Prompts, **Get Prompt** (its template, users and size), Create Prompt, Update Prompt (front matter and template) and Delete Prompt.
