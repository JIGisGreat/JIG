# Prompts

> Status: Implemented (`prompts/`, `nodes/library/prompts.py`): the prompt asset kind, and using one in a workflow, an agent or a chat. The Prompts editor is [editors/prompts.md](../editors/prompts.md), and `/` in a chat's composer inserts one ([editors/chat/composer.md](../editors/chat/composer.md)). How agents use them is [agents/](agents/README.md).

A **prompt** is a reusable template. It's an asset kind ([library/assets.md](../library/assets.md#kinds)) with the key `prompt:<id>`. It's kept as a Markdown file, `data/prompts/<id>.md`, laid out like a skill's `SKILL.md`: YAML front matter with its id, name, description, variables and asset metadata, then the template.

```markdown
---
id: 3f1c9a…
name: Summarize
description: A short summary of a text
catalogue: 3f1c…
variables:
- name: words
  type: int
  default: 50
  description: How long the summary is
---
Summarize this in {words} words:

{text}
```

- **The template** uses Format String's syntax ([graph/nodes/item-lists.md](../graph/nodes/item-lists.md)):
  - `{name}` for a variable;
  - format specs, such as `{price:.2f}`; a placeholder inside one, as in `{price:{width}}`, is a variable too. A width or precision is 1,000 at most, so a template from a package or a model can't ask for gigabytes (`{name:>1500000000}`);
  - `[…]` into a JSON value (`{user[name]}`), and only that: a placeholder reads no attribute (`{name.__class__}` fails), so a template reaches nothing of Python's;
  - `{{` and `}}` for literal braces.

  A list, object, bool or null is filled in as JSON (`true`, not Python's `True`). Some templates can't be read: a lone `{`, or a placeholder that isn't a name, such as the start of a JSON example `{"a": 1}`. Such a template is reported with the prompt, and filling it fails. Its placeholders still count as variables, so a stray brace doesn't take sockets away from the workflows that use it.
- **Variables** each have a name, a type, an optional default and description, and a stable id. The name is a placeholder, so it holds letters, digits and `_`. The type is one of Format String's: string, float, int, bool, JSON, any. The id is written only when it differs from the name, so renaming a variable keeps links to its socket. A placeholder the front matter doesn't list is a string variable with no default, so a file written by hand works as it reads.
- **Ids and names.** A new prompt gets a new id, as an agent does, and the id is what workflows link. Its name is unique, as in Blender. A new prompt, a rename or an import whose name another prompt already has gets `.001` (`.002`…). So three New Prompts are New Prompt, New Prompt.001 and New Prompt.002, and Duplicate gives the copy the next number. The id is in the front matter too, so it goes with the file. A file renamed by hand, or exported under the prompt's name and imported elsewhere ([library/sharing/exporting.md](../library/sharing/exporting.md#a-single-prompt)), is still the same prompt, and workflows that link it still find it. A file without an id (written by hand) is known by its name, and gets that name as its id in its front matter when next saved. Fields and menus show a prompt's name, never its key ([graph/nodes/input-widgets.md](../graph/nodes/input-widgets.md#suggested-values)).
- **Filling** takes each variable from the values given, else its default, else its type's empty value (`""`, `0`, false).
- **Only the engine reads the file** (`prompts/`). Everything else (nodes, the editor, chats) gets the template, the variables and the filled-in text through the operations, never the Markdown.
- **What's read is kept** until the file changes. Every listing checks each file's time and size, and reads again only the files that changed. So a file edited by hand, or by another program, is seen at once. The change is announced, so lists and workflows that link the prompt follow it ([architecture/file-watching.md](../architecture/file-watching.md#whats-watched)). 300 prompts list as fast as a few: a new prompt, named against the others, takes 5 ms instead of 51. Skills' `SKILL.md`s and workflows' files are kept the same way (`storage.ReadCache`).

## Using prompts

**In a workflow**, a prompt is a **linked group** ([graph/groups.md](../graph/groups.md#linked-workflows)). Adding it from the Add menu's assets (or the toolbar) adds an instance. Its input sockets are the prompt's variables, with their defaults, and its one output is the filled-in **Text**. Its definition is built from the saved prompt: Group Input → Format String (the template, an item per variable) → Group Output. So it behaves as any linked group does:

- it follows the saved prompt;
- it can be entered (Tab) and looked at, but not changed;
- it survives a missing prompt with its last sockets;
- **Make Local** copies it in as an ordinary group holding the Format String.

Its key goes in the workflow's `groups` table like a link key, with `"link": {"prompt": "<id>"}`.

**As an agent's system prompt**, a prompt is chosen in the Agents editor's System Prompt menu. It's filled in with its variables' defaults each turn ([agents](agents/agents.md)). So many agents can share one set of instructions and follow it as it's edited.

**Fill Prompt** is for a prompt chosen while the workflow runs (from a socket, an agent, a list): a prompt key goes in, the text comes out. Its variables come from two places:

- **Variables**, an [item list](../graph/nodes/item-lists.md) of sockets, each named as a variable. While Prompt isn't linked, the list is made from the chosen prompt's variables, with their types and defaults.
- **Values**, an object of name → value, such as a model or another node builds.

A socket wins over Values for the same name, and the rest take their defaults.

Prompts are made and changed in the **Prompts editor** ([editors/prompts.md](../editors/prompts.md)): the template, its variables, a form to try it, and the workflows and agents that use it. Open, in the banner inside a linked prompt, shows the prompt there (or in a Text Editor when the workspace has no Prompts editor). Nodes change prompts with Create Prompt and Update Prompt, and the file can be edited in the Text Editor too. **In a chat**, typing `/` in the composer lists the prompts. Picking one fills in its variables in a small form, through the same fill as Fill Prompt, and puts the text in the message ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md)).

## Nodes

| Node | Does |
|---|---|
| Fill Prompt | A prompt's text, filled in from an object of values; a prompt used as it is goes in as a linked group instead |
| List Prompts, Get Prompt, Create Prompt, Update Prompt, Delete Prompt | Prompts as data; Get Prompt adds its template, the workflows and agents that use it and its size |

## Open questions

- None for now.
