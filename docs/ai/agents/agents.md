# Agents

> Status: Implemented (`agents/`, the `nodes/agents/` pack).

An agent is a behaviour plus the values of its inputs: a model, a system prompt, tools and the rest. This page covers an agent's file and settings, its memory, the tasks it keeps, and the agents and workflows JIG ships. The nodes that list, make and change agents are with the chat nodes ([Chats](chats.md#nodes)).

An **Agent** is a configured agent, made the way a custom model is in Open WebUI: give it a name, pick a base, write a system prompt, choose its tools. It's an asset of kind `agent` ([library/assets.md](../../library/assets.md#kinds)), key `agent:<id>`, stored in `data/agents/<id>.json`, and it relates to its behaviour as a group instance does to its definition: the behaviour is how it works, the agent is the values.

```jsonc
{
  "format": "jig.agent", "version": 3, "id": "assistant", "name": "Assistant",
  "description": "A general assistant…", "catalogue": "…",
  "behaviour": "lib:default-behaviour:root",
  "values": { "agent_model": "qwen3", "agent_system": "…", "agent_tools": [ … ], "agent_skills": [], "memory": true },
  "prompt": null, "prompt_variables": {}, "tool_approval": "default",
  "icon": "lucide:sparkles", "greeting": "Hi! …", "voice": "",
  "avatar": "avatar-3f2a….png", "background": null,
  "properties": [ { "name": "Notes", "type": "text", "value": "…" } ],
  "asset": { "tags": [], "author": "", "licence": "", "copyright": "" }
}
```

**Its settings** are edited in the Agents editor ([editors/agents.md](../../editors/agents.md#body)):

| Field | What it sets |
|---|---|
| Name, icon, description, avatar | How it's shown. The avatar is a picture copied into the agent's folder, `data/agents/<id>/` (`avatar` and `background` are file names there) |
| Greeting, voice, background | Its chats: the greeting opens a new one; its replies are [read aloud](../../editors/chat/composer.md#reading-aloud) in the voice (`voice`, one of Speak Text's by key, empty for Phonon's default); the background picture is shown behind them |
| Pinned | Shown at the top of the Chats list, to start a chat with it in a click ([editors/chat/chats-list.md](../../editors/chat/chats-list.md)) |
| **Behaviour** | A behaviour, by link key. Only saved workflow assets with usage Behaviour are offered (the engine refuses others); the default behaviour is the one new agents start on. Open shows it in a node editor |
| **Model** | Agent Input's Model, suggesting the installed models |
| **System Prompt** | Agent Input's System Prompt: the text written in `values`, or a prompt asset's (`prompt`, its key), filled in each turn with the agent's values for its variables (`prompt_variables`, by variable id) and the prompt's defaults for the rest, so it follows the saved prompt. The written text is kept while a prompt is chosen. A prompt that's gone stops its turns with why, as a behaviour that's gone does |
| **Profile** | Agent Input's Profile: a [model profile](../models/nodes.md#model-profiles) for its model, or None, whose options the Agent node sends under its own; Temperature and Context Length the agent hasn't set itself are the profile's, if it sets them |
| **Max Steps**, **Temperature**, **Context Length**, **Thinking** | How the model runs: Agent Input's sockets of those names, so each agent sets them without a behaviour of its own, with the Agent node's limits (the engine reports them in `hints` with the rest) |
| **Tools** | Agent Input's Tools: the [tool picker](../tools/choosing-tools.md) |
| **Tool Approval** | How its tools set to Default ask (`tool_approval`): given to those entries when a turn starts, its behaviour's Tools when it sets none of its own, and the tools its behaviour joins in itself, so a tool's own setting still wins and what's saved stays Default ([approving](../tools/approving.md)) |
| **Skills** | Agent Input's Skills: the skill picker |
| **Other Settings** | The behaviour's own Group Input sockets, drawn with the same widgets as a group instance's inputs (the engine reports how each looks from what it's linked to inside, `target_info`'s `hints`) |
| **Other Outputs** | The behaviour's own Group Output sockets, listed with their types and descriptions. Nothing to set: they say what each turn gives besides the reply |
| Notes | The user's own fields (a name, Text, Number or Link, and a value), as Blender's custom properties (`properties`). Agents don't read them: a behaviour couldn't know what one means (review Q10) |

- **Asset or not.** An agent's description and catalogue are its own (version 1 kept them in `asset`; version 2 called the behaviour `workflow`, and its default `default-agent`; both are read as version 3). `asset` is the rest of the metadata while it's an asset, or `null`: an agent that isn't one is chatted with, assigned and automated as usual, but isn't offered as a tool to other agents ([library/assets.md](../../library/assets.md#kinds)). New agents are assets.
- **Many agents, one behaviour.** A coding agent, a research agent and a note-taker can all use the default behaviour with different models, prompts and tools. A new behaviour is only needed for a new *way* of working.
- **Following the behaviour.** Editing the behaviour changes every agent on it. An agent's values for inputs the behaviour no longer has are ignored; a new input starts at its default.
- **What a turn is given** is the agent's values with its prompt filled in and its Tool Approval applied (`Operations.agent_values`), wherever it runs: a chat, Send to Agent, a task, an automation, or as another agent's tool. Agent Size counts the same system prompt.
- Changes are saved once typing settles, as undo steps. An agent can be deleted (its chats stay, and ask for another agent).
- Agents are offered wherever an agent is picked: a new chat, a chat's sidebar, a task's assignee ([automation/tasks.md](../../automation/tasks.md#doing-a-task)), an automation ([automation/automations.md](../../automation/automations.md#shape)), and the [Agent Tool](../tools/choosing-tools.md) node.

## Memory

An agent's memory is a graph in the user database: each memory a record in `memory`, with its text, time and embedding, linked by [edges](../../architecture/database/records.md#edges) to what it's about and to the memories it follows from.

- **The agent names what a memory is about**, as Remember's **About**: a record's id (`people:tim`), linked if it's there and left out if it isn't, or a name (*Tim's garden*, *tea*), a record in `topic` whose key is the name in lower case, so every memory naming it shares it. Its **Follows From** takes the ids of memories it adds to or corrects, from Recall or an earlier Remember. Each is a list, or one name or id alone. The edges are in `about` and `follows`, made as tables of edges by the first Remember. The agent names them, rather than a model asked after each Remember, which would cost a call and pick less surely, the more so with a small local model.
- **Remember gives back** the memory's id, text and time, what it's about (a topic by its name, a record by its id) and the ids it follows from, so the agent can see what was linked.
- **Recall follows the edges** out from its five closest matches: each match with its id, time, closeness (`score`, 1 the same) and what it's about, then up to five more, newest first and without a score, that follow from a match, that a match follows from, or that are about the same things. So asking about tea with Tim finds the note about growing mint for it, though their words are far apart.
- **Deleting what a memory is about** deletes the edge with it, and the memory stays; deleting a memory deletes its edges.

## Tasks for agents

The default Assistant has the task nodes as tools (List Tasks, Create Task, Complete Task), so it can keep a to-do list. A task assigned to an agent, with no workflow of its own, is sent to that agent by its Run ([automation/tasks.md](../../automation/tasks.md#doing-a-task)).

An agent doesn't know its own key, so the task nodes take `me` for it: List Tasks' assignee **This Agent**, and the assignee `me` in Create Task and in Update Task's Changes. It's the agent whose turn is running (`ctx.agent`): the one asked, when one agent asks another, and the user outside an agent's run.

In a chat, its working steps go in the chat's own list rather than the user's: Create Task puts a task given no list there, and Create Task and List Tasks take `this` for it, as the chat nodes take `this` for the chat. The user sees and ticks them off in the chat's sidebar ([editors/chat/chat-editor.md](../../editors/chat/chat-editor.md#sidebar-n)). The agent adds to the user's lists when asked, by naming one, and the list is deleted with the chat ([automation/tasks.md](../../automation/tasks.md#chats-lists)).

## Default content

JIG ships ([library/sharing/defaults.md](../../library/sharing/defaults.md)):

- **Default Behaviour** (`default-behaviour`): the behaviour new agents start on. Agent Input feeds an Agent node, with Tell It the Date on, whose Tools go through **Agent Memory**. Its History goes through **Compact History**, which summarizes the older part once it nears the window ([context.md](../context.md#compaction)). The agent's Profile, Max Steps, Thinking, Temperature and Context Length go to the Agent node's, Context Length at 0, the window that fits ([context.md](../context.md#the-context-window)), until the agent sets it; a behaviour from before they were added gets those links as it's read ([graph/model.md](../../graph/model.md#versions-and-migration), versions 6 and 15).
- **Name Chat**: a workflow asset in *AI › Agents*, both behaviours', on their Group Output (Chat), so it runs each turn without feeding the reply. On a chat's first turn (its History is empty, and Chat isn't: a task's or an automation's turn has none, and isn't named) it waits for the Reply, sends the agent's model the message and the reply's first 1,000 characters asking for a title of three to six words, trims quotes, asterisks and a full stop from the answer, and sets it with **Update Chat**. Later turns pass the chat through untouched, so a title the user gives stays. Its Chat node is labelled Title, so what it wrote shows in the turn's sidebar under Written on the Way ([editors/chat/chat-editor.md](../../editors/chat/chat-editor.md#activity)).
- **Agent Memory**: a workflow asset in *AI › Agent Tools*, both behaviours': the agent's tools joined with Remember and Recall when its **Memory** input is on and the chat isn't temporary.
- **Remember** and **Recall**: workflow assets in *AI › Agent Tools*, an agent's [memory](#memory). Remember embeds a text (with the default embedding model, [JIG's own](../models/runtime.md#the-embedding-model) unless another is set), stores it with the time in the `memory` table of the user database and links it to what it's about and the memories it follows from; Recall finds the five memories closest in meaning and those their links reach. So an agent's memory is ordinary records the user can see, edit and delete in the Database editor, and draw in its [Graph view](../../editors/database.md#graph).
- **Assistant**: an agent on the default behaviour with the **Core** prompt, Current Time, the task nodes and Summarize Text as tools (Summarize Text's Model [set](../tools/nodes-as-tools.md#set-inputs) empty, so it uses the default chat model, as a model can't give one), the Prompt Architect, Skill Architect, Widgets, JIG Docs, Charts, Documents, Spreadsheets, Layouts, Themes, Database and Building Workflows skills ([skills/features.md](../skills/features.md#the-widgets-skill), [the JIG Docs skill](../skills/features.md#the-jig-docs-skill), [the Charts skill](../skills/documents-and-data.md#the-charts-skill), [the Documents skill](../skills/documents-and-data.md#the-documents-skill), [the Spreadsheets skill](../skills/documents-and-data.md#the-spreadsheets-skill), [the Layouts skill](../skills/features.md#the-layouts-skill), [the Themes skill](../skills/features.md#the-themes-skill), [the Database skill](../skills/documents-and-data.md#the-database-skill), [the Building Workflows skill](../skills/features.md#the-building-workflows-skill)), and Memory on.
- **Proofreader**: an agent on the default behaviour with the **Proofreader** prompt, for Canadian English, with Memory off.
- **JIG Help**: an agent on the default behaviour with the **JIG Help** prompt, which answers questions about JIG from its docs, with the JIG Docs and Widgets skills, at most 10 steps, and Memory off.
- None has a picture or a model of its own: they use the default chat model, which the user picks (the Inbox has a task saying so).
- **Clear Temporary Chats**: the workflow and the automation described [Temporary chats](chats.md#temporary-chats).
- **Clear Old Branches**: a workflow on the Clear Old Branches node and an automation running it at start-up and each night at 1:00, as Clear Temporary Chats', deleting chats' versions no longer shown for longer than Keep Old Branches ([context.md](../context.md#branches)).
- **Compact History**: a workflow asset in *AI › Context*, with the **Summarize Conversation** prompt it summarizes with ([context.md](../context.md#compaction)).
- **Dynamic Context**: the second behaviour, picked in an agent's Behaviour: the default's, with **Chat Context**, a workflow asset in *AI › Context*, sending what Search Chat History finds for the message that the history doesn't have after the summary ([context.md](../context.md#two-default-behaviours)).
