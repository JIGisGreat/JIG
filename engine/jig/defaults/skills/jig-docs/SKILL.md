---
id: jig-docs
name: JIG Docs
description: "Look things up in JIG's own documentation before answering how JIG works. Use whenever the user asks how to do something in JIG, what a node, editor, menu, shortcut or setting does, where something is, or why JIG behaves as it does, and before building or changing a workflow, agent, automation or dashboard you aren't sure how to make, even if they don't say \"docs\" or \"help\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:docs.search"
  - {"kind": "node", "ref": "docs.read", "set": {"subsections": false}}
---

# JIG Docs

JIG carries its own documentation: how its graph, nodes, editors, agents, automations and operations work, exactly. It's newer than what you learned in training, so what you remember about JIG, or about apps like it (Blender, ComfyUI, n8n), may be wrong for JIG. Loading this skill lent you two tools to read the docs. Use them rather than guessing.

## When to look something up

- The user asks how to do something in JIG, what something does, where it is, or why it works as it does.
- You're about to name a node, menu, editor, shortcut, setting or socket and you haven't read it in the docs in this chat.
- You're about to build or change something in JIG and aren't sure how it's made.

Don't look up what isn't about JIG (general knowledge, the user's own data), or what you've already read in this chat.

## How

1. **Search Docs** with a few words naming the thing, the way the docs would say it: `linked workflows`, `automation schedule`, `group input`. Leave By as Both. Each section found has its page's path and title, its heading and its text.
2. If a section answers it, answer from it. If its text stops short, or points to more, **Read Doc** for the rest. Read Doc reads one section at a time, never a whole page: a heading's own text, down to the next heading, with the page's headings, each with its anchor, to choose the next. So give it the `page` and the `heading` you want (one under the section found, or after it), or the page alone for its opening and headings when you don't know which. A long subject is a folder of pages: its path alone (`docs/editors/window`) is its overview, which lists its pages. A link in what you read is a path to read the same way (`docs/graph/groups.md#linked-workflows` is Page `docs/graph/groups.md`, Heading `linked-workflows`).
3. If nothing fits, search again in other words, or Read Doc with Page empty and Heading `map` for the map of every page, each with what it covers; then the likeliest page alone, for its opening and its headings to choose from.

Two or three calls are usually enough. Read only the sections you need, and stop once you have the answer.

## Answering

- Answer from what you read, in your own words, briefly. Use JIG's names for things exactly as the docs do (Group Output, Add › Utilities › System, Preferences › AI).
- Say where it's written, by the page's title and the heading (*Forms and tooltips › Tooltips*), so the user can read more in Help › Docs.
- Each page starts with its status. What it calls **Planned** isn't built yet: say so, rather than telling the user to use it.
- If the docs don't cover it, say that, and give your best guess as a guess.
