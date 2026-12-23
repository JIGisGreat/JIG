# Skills

> Status: **Implemented** (`src/lib/editors/agents/SkillsEditor.svelte`, editor type id `skills`). An editor for skills ([ai/skills/README.md](../ai/skills/README.md)), laid out like the Agents editor ([agents.md](agents.md)). The Resource Manager's Open shows a skill here.

The Skills editor follows **Open WebUI's Workspace**, as the Agents editor does ([agents.md](agents.md#departures-from-open-webui)). A skill is in the **Agent Skills** format: a `SKILL.md` and the files beside it. So skills made elsewhere work here.

## Header

- **On the left:** the Skill and View menus.
- **In the middle:** the [selector](window/area-header.md#the-data-block-selector). Its browser lists every skill ([window/area-header.md](window/area-header.md#browsers): New Skill, Recent for the last saved, All by catalogue), a second way to switch beside the list. Then the skill's name, which you edit to rename it, with a dot while there are unsaved changes; then **Save** and New.
- **On the right:** the list and sidebar toggles.

## List (T)

The list shows every skill: its name and the start of its description. At the top are a search field, New Folder and New Skill. Skills are filed in **folders**, which are catalogues ([library/assets.md](../library/assets.md#folders)). Click a skill to edit it; Up and Down move through the list.

Right-click a skill, or use the Skill menu, for:

- **Duplicate:** copies its front matter and instructions, named `.001` as in Blender. Its other files stay with the original.
- **Open SKILL.md:** opens it in a Text Editor.
- **Move to Folder**.
- **Add to** and **Remove from:** a project or collection ([library/projects.md](../library/projects.md#collections)).
- **Delete** (X): asks first, and can't be undone, since it deletes the skill's folder.

## Saving

A skill is a document, saved by hand ([window/saving-and-undo.md](window/saving-and-undo.md#saving)). Changing its name, description, instructions, tools or sidebar fields changes a draft. The draft is kept for the session, so choosing another skill keeps the changes.

- **Save** (`Ctrl+S`, or Save next to its name in the header) or Auto Save writes it.
- The Skill menu's **Revert** drops the changes.
- A skill with unsaved changes has a dot in the list and inside its name in the header, and its workspace's tab is marked.
- A change made elsewhere (the Text Editor, a node) shows here while there's nothing unsaved. Otherwise saving replaces it.

## Body

The body is a page-wide form, with labels above the fields ([window/forms.md](window/forms.md#forms)).

- **Name** and **Description:** from the `SKILL.md` front matter. The description is what an agent reads to decide whether to load the skill. Each change is an undo step.
- **Instructions:** the rest of `SKILL.md`, in the design system's `CodeEditor` (Markdown, wrapped). Typing becomes one undo step once it settles. Ctrl+Z while typing in it undoes typing, as in any text field.
- **Tools it lends:** what an agent that loads the skill is offered for the rest of its turn ([ai/skills/how-skills-work.md](../ai/skills/how-skills-work.md#skills-as-helpers)). They're chosen in the tool picker agents use: nodes and categories, workflows, catalogues and agents, each with its approval and set inputs, and their size.

## Sidebar (N)

- **Catalogue**, **Tags**, **Author**, **Licence** and **Copyright:** the asset metadata, kept in its front matter. A skill is always an asset, so a new one starts with the [defaults](../library/assets.md#defaults).
- **Size:** what loading it adds to a conversation, roughly in tokens. Its description is in every call of the agents that have it.
- **Used by:** the agents whose Skills include it, directly or through a catalogue. Click one to show it in the Agents editor.
- **Files:** its other files (scripts, references, templates), each opened in a Text Editor, and its folder.

## Nodes

The skill nodes ([ai/skills/how-skills-work.md](../ai/skills/how-skills-work.md#nodes)) are List Skills, **Get Skill** (its instructions, files, users and size), Create Skill, Update Skill (front matter, instructions and tools) and Delete Skill.
