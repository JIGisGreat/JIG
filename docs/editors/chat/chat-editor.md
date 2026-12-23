# The Chat editor

> Status: **Implemented.**

The Chat editor shows one conversation. This page covers its background picture, the list and header, the messages and how a reply comes in, versions and summaries, the sidebar, how the editor shows what the agent is doing, and the nodes behind it. Writing and sending are on [The composer](composer.md), and widgets in replies on [Widgets in a chat](widgets.md).

## Chat

**Its picture.** The conversation is shown over a picture, the first of:

1. the chat's own picture (Background in the sidebar, or Background Picture… in the Chat menu);
2. its agent's chat background ([agents.md](../agents.md#body));
3. the area's background (its Editor Settings, or else Preferences', [window/backgrounds.md](../window/backgrounds.md)).

The picture is drawn as the area's [background](../window/backgrounds.md) is, with the area's effect over it. But it's dimmed and blurred as the picture itself says: **Dim and Blur belong to their picture**. So a chat's own picture and its agent's each have the pair, half dimmed and sharp until set, and the area's apply only to the area's picture.

- **Background Picture…** in the Chat menu (or Choose in the sidebar) picks the chat's own picture. It's copied into the chat's folder (`data/chats/<id>/`).
- **Remove Background Picture** shows its agent's again.
- These, and its Dim and Blur, are undo steps. Deleting the chat deletes its pictures.

**List (T):** the Chats list ([chats-list.md](chats-list.md), the same one, `ChatList.svelte`) is the editor's toolbar, with its own search and agent filter at the top.

- Clicking a chat shows it here, whatever Keep This Chat Here says, and the one shown is selected in the list.
- The list's keys (Up, Down, F2, X) work while the pointer is over it.
- It's open in a new Chat editor. It's closed in areas from before it, and in the shipped Chat workspace and Home, which have a Chats list beside them or little room.

**Header:**

- **In the middle**, the [selector](../window/area-header.md#the-data-block-selector):
  - a browser of chats ([window/area-header.md](../window/area-header.md#browsers)): New Chat and New Temporary Chat; **Recent**, the last used; **Pinned**; and **All**, pinned chats then the rest under Today, Yesterday, Previous 7 Days, Previous 30 Days and the months, as the list's Recent. It lists the newest 1,000; what's typed in its search is searched in the engine as typing settles, by titles and messages as the list's search is, and the browser shows what it found, an older chat too;
  - the chat's title, which you edit to rename it;
  - for a temporary chat, a mark saying so, and **Keep Chat**;
  - New;
  - **Keep This Chat Here**, a pin: choosing a chat in a Chats editor leaves this area as it is.
- **On the right:** Stop while a reply is being written, Read Replies Aloud, and the list and sidebar toggles.
- **Menus:** the Chat menu has the same actions, plus Pin, Regenerate Reply and Delete Chat. The View menu has List, Sidebar and Open Behaviour.

**Empty states:**

- **A new chat isn't saved until its first message.** New Chat, New Temporary Chat, a pinned agent's row, Chat with It and File › Add › Chat show an empty chat with its agent, and sending the first message makes the chat (New Chat, temporary if it was started so) and sends it, so one left empty leaves nothing in the list. Until then a temporary one's Keep Chat makes it an ordinary one, and a second Enter while it's made is ignored rather than making another; the message always goes to the chat it was written in. Started from a Chats list, it's selected there once made.
- **Moving on before it's made.** If another chat is picked in the area first, the message is still sent to the new chat and stays in the composer; a temporary one is deleted unsent instead, since nothing shows it.
- A new chat shows its agent's avatar, name and greeting, a third of the way down. It has Edit Agent when the agent has no model or default, and the offer [below](#no-model-yet).
- With no agents, the editor offers **Add JIG's Assistant**. That brings back the shipped agent and the workflows it needs through Restore Defaults ([library/sharing/defaults.md](../../library/sharing/defaults.md)).

### No model yet

A new install has no default chat model, and the shipped agents choose none, so the first chat can't be answered. Where that shows, under a new chat's greeting and under a reply that failed for want of a model, the chat says so and offers one:

- **Use {model} as the default chat model?**, with a button, **Use {model}**, that sets Preferences › AI › Default Models' chat model to it. The model is the first chat model, of every connection's in the model pickers' order, whose details say it can use tools (Model Info's capabilities), since an agent's tools need one. Twelve at most are asked about.
- **Failing that,** the first whose details say nothing of what it can do. An online service's (OpenAI's, Anthropic's, Google's) don't say, and their chat models use tools, so an install with only an online connection is offered one.
- With none, it says to add one in Preferences › AI.

What it found is kept until a connection, a variable or the models change. An agent with a model of its own is never offered one, and nothing is offered, or asked about, while a default chat model is set: the chat waits for the defaults to be read before saying there's none.

A temporary chat is deleted when the last Chat editor showing it moves on, unless it was kept ([ai/agents/chats.md](../../ai/agents/chats.md#temporary-chats)).

## Conversation

The conversation is the messages, as the chat shows them and as a reply comes in.

- **Messages:** each is in a box drawn as the toolbar and sidebar are.
  - The user's are on the right, tinted with the primary colour.
  - The agent's are on the left, under its avatar and name, rendered as Markdown by the design system's `Markdown`. HTML in the text is shown as text, and only http(s) and mailto links are made. A picture from the web loads on a click, so a reply can't leak what it read in a picture's address, unless Preferences allows its site or every site ([preferences/interface.md](../preferences/interface.md)).
  - Tool traffic isn't shown as messages. What the model wrote alongside its tool calls is part of the turn's [steps](#activity).
  - A failed reply shows its error. A stopped one says so, and keeps what it had written.
- **Long chats** load 200 messages at a time, with Earlier Messages above. Only the latest 40 are drawn at first, and 40 more each time the reader scrolls up near the top, with what's in view staying where it is. Earlier Messages shows once every loaded one is drawn. Drawing all 200 took a third of a second.
- **Following and jumping back:** the conversation follows new messages down unless the reader has scrolled up. Scrolled up more than two screens, a round button above the composer scrolls smoothly back to the latest message (at once with reduced motion). It then draws only the latest 40 again.
- **A reply streams in** as it's written, from its run's events ([ai/agents/chats.md](../../ai/agents/chats.md)). Reloading the page mid-turn picks the turn up again. It's drawn again at most every tenth of a second, and less often as drawing it takes longer (four times its drawing's time apart), so a long reply leaves the page free for typing.
- **On a message** (shown on hover):
  - copy;
  - on the user's, edit and send again as a new version, the old one kept beside it ([below](#branches));
  - on the last reply, regenerate. Chat runs never reuse cached results ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)).
- **View:** the boxes have [view options](../window/toolbar-and-sidebar.md#view-options) of their own rather than following the toolbar and sidebar's. So a chat over its agent's picture can show it through them while the regions stay solid.
  - **Message Boxes** is Solid (the default) or See-through, which blurs what's behind them as an overlapping toolbar or sidebar does.
  - While it's See-through, **Message Opacity** (72 %) and **Message Blur** (8 px) set how, as Preferences › Interface's Opacity and Blur set the regions'.
  - **Message Outlines** (off) draws the regions' edge around each box.

  They're set for every Chat editor in Preferences › Interface › Editors › Per Editor, and for one area in its Editor Settings › View, which offers Preferences' first. A number set there has a button back to it.

### Branches

Editing a message or regenerating a reply starts a branch beside the old one, as Open WebUI's do ([ai/context.md](../../ai/context.md#branches)).

- A message with others beside it shows `‹ 2 / 3 ›` under it, always rather than on hover (`MessageVersions.svelte`).
- The arrows show another version, with what followed it when it was last shown. That's an undo step (Show Version). They're off while a turn runs.
- The edit box says how long the old version is kept, from Keep Old Branches: "The old version is kept for 30 days.", or until the chat is deleted.

### Summaries

A behaviour can compact the history ([ai/context.md](../../ai/context.md#summaries)). Where it did, a line after the last message summarized says "Earlier messages summarized". Clicking it unfolds the summary sent in their place, in a box like a message's, and clicking again folds it (`SummaryLine.svelte`). The messages stay as they were, and a page of earlier messages counts only messages.

### Sidebar (N)

- **Agent:** the chat's agent as a row ([agents.md](../agents.md#list-t), with the loaded dot), and **Edit Agent**, which shows it in the Agents editor, where its settings are ([agents.md](../agents.md#body)). Changes there apply to every chat with that agent.
- **Background:** whose picture is shown (this chat's, its agent's or the area's), and Choose or Change. For the chat's own picture, Remove and its **Dim** and **Blur**: the same controls as the area's background (`PictureFields.svelte`).
- **Project:** **Runs In**, the project the chat's turns run in. A chat made in a project starts with it ([library/projects.md](../../library/projects.md#runs-carry-their-project)).
- **Tasks** (`ChatTasks.svelte`): shown once the agent has put a task in the chat's list ([automation/tasks.md](../../automation/tasks.md#chats-lists)). It lists the tasks with their subtasks under them, and how many are done. Each has a round check box to tick it off or open it again, an undo step as in the Tasks editor. Double-click one to show it in a [Task editor](../task.md).
- **A turn in full** (`TurnSteps.svelte`):
  - what the model thought;
  - what its other nodes wrote (**Written on the Way**, [below](#activity));
  - each tool call on the design system's `Timeline`, with its status and time, its arguments, its result and how it was allowed. **Nodes** under a call shows what its run went through, with their inputs and outputs, as Info shows a run ([info.md](../info.md)), while the engine keeps the run (the last 50);
  - below them, the behaviour's **other outputs** for that turn, each by name with its value ([ai/agents/behaviours.md](../../ai/agents/behaviours.md)).

  It shows the latest turn, following new ones, or the one whose status line was clicked. The arrows step through the chat's turns.

## Activity

A chat shows what the agent is doing without filling up with it.

- **A status line** is above each reply. While the turn runs, it's a few words, replaced as it goes: "Waiting…", "Thinking…", "Using Search Records…", "Working on it: Save Text" for a node inside a tool, "Waiting for your approval", "Writing…". It has a spinner and the time so far.
- **When the turn ends,** it's a summary: "Thought · used 3 tools · 12 s", with denied and failed calls counted. Failed steps make it red. The summary comes from the reply's saved activity, so it stays after the run is forgotten.
- **Clicking it** opens the sidebar on that turn's steps. The conversation never expands them.
- **Every agent's thinking and steps.** The sidebar shows the thinking of every node in the turn that thought (Agents, plain chat nodes with thinking on, agents used as tools), and every tool call.
  - When there's more than one node, each node's thinking is under its name, and each call says who made it ("Researcher: Search Records").
  - The thinking and what the turn wrote on the way are boxes of at most 24 rem that scroll. While the turn runs, they follow the end of what's written, unless you scrolled up to read.
  - A code block in them wraps rather than scrolling sideways.
- **Only the reply in the chat.** A behaviour can have several Chat or Agent nodes. Only the reply's node, the nearest to the Agent Output's Reply, writes in the chat. What the others wrote, such as a planner's plan or an agent used as a tool, is the turn's: it's under each one's name in the sidebar, with the thinking ([ai/agents/chats.md](../../ai/agents/chats.md)).
- **Only this chat's activity.** The steps come from the turn's own run, nested tool runs included, never from other runs in the queue.
- **Approvals don't hide.** A call waiting for approval shows its question above the composer until it's answered ([The composer](composer.md#composer)).

## Nodes

Sending a message is a run of the agent's behaviour. So the Chat editor's actions are the chat nodes in [ai/agents/chats.md](../../ai/agents/chats.md#nodes):

- **Chats:** New Chat, Append to Chat, Show Widget in Chat and Keep Widget from Chat ([Widgets in a chat](widgets.md)), Get Chat, List Chats, Search Chat History, Update Chat (rename, pin, Keep Chat, the version shown, its project), Set Chat Picture, Delete Chat, Clear Temporary Chats, Clear Old Branches and Send to Agent.
- **Folders:** List Chat Folders, New Chat Folder, Update Chat Folder (rename, move), Delete Chat Folder and Move Chat to Folder.
- **Pinning an agent** is Update Agent (`pinned`).
- **Export as Markdown** is Get Chat's Markdown, written as Save Text writes it. So a workflow exports a chat with those two nodes.
