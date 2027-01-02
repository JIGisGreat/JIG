# Widgets in a chat

> Status: **Implemented.**

An agent can show a widget in its reply: a small interface of controls and data, built as the Layout Editor's widgets are ([layout-editor/README.md](../layout-editor/README.md)). This page covers how a widget gets into a chat and is drawn there, what it's allowed to run, answering the agent through it, and keeping one as your own.

## Widgets

A widget in a chat is either a saved widget, named by its key, or one made for the chat. One made for the chat is a layout document of type Widget, kept in the message record with the rest of the message. So it goes with its branch, with the chat's backups, and with the chat when it's deleted. It's no layout of the user's until it's kept ([Keeping one](#keeping-one)).

- **Show Widget in Chat** shows one. It's an operation (`POST /api/chats/{id}/widgets`) and a node in Chats, which agents can be given as a tool.
  - It takes a Chat (`this` in a turn), a Widget key or a Layout, and its Parameters' values, each by its name or id.
  - In the chat's own turn, the widget joins the reply as it's saved, ten at most. Otherwise it's an agent's message of its own.
  - It asks no one, so an agent shows one only in the chat it's answering. Showing one in another chat is Append to Chat's work, which asks first.
  - A layout is checked as Create Layout checks one, with no asset, catalogue or project of its own. Every widget it shows must be there.
- **Agents learn how from the Widgets skill** ([ai/skills/features.md](../../ai/skills/features.md#the-widgets-skill)). It teaches the format, its components and answering, and lends Show Widget in Chat while it's loaded. JIG's Assistant has it.
- **A message keeps** `widgets`, each with:
  - an id of its own there;
  - the saved widget's `widget` key, or its own `layout`;
  - `params`, by parameter id.

  Get Chat gives them. The history an agent is sent names each (`[Widget: Order]`, a saved one by its name now), so the agent knows what the user saw.
- **Drawn under the reply's text** (`MessageWidget.svelte`), working as on a dashboard.
  - It's drawn at its width in a dashboard's cells, each 5.5rem with the gap between them, no wider than the message, and as tall as what it shows.
  - A saved widget shows as it's saved now. One that's gone says so.
  - Nested widgets and Repeat work as anywhere.
- **Its scope** ([layout-editor/running-and-rendering.md](../layout-editor/running-and-rendering.md#running)) is the message and the widget, kept for the session (until the chat is deleted). So every area showing the chat shows the same values and runs a source once.
  - Its data sources run through the chat (`POST /api/chats/{id}/messages/{message}/widgets/{widget}/sources/{source}/run`). The engine runs only what the saved message names, in the chat's project (a saved widget in its own, if it has one).
  - The queue and the log name the widget and the chat, and its run is no reply.
  - A chat of 200 replies with widgets opens in about the time one of plain replies does, its latest 40 drawn.
- **Right-click it, or use its corner's menu,** for Keep as Widget and what follows from it ([Keeping one](#keeping-one)). A saved widget's menu offers Open in Layout Editor.

## What a widget runs

A widget an agent made is the agent's work: the agent wrote what each button runs, and its label. So what it runs, by itself or pressed, is only what the agent could run as its tool without asking you.

The message names the agent that showed it (`agent`), and the engine checks each run. Its workflow must be among the agent's own tools (by its entry or a catalogue's), and either:

- have no side effects;
- have them set to Never Ask (the tool's setting, or else the agent's, or else Preferences'); or
- be allowed for this chat.

Once the chat has read something from outside JIG, only the last of these holds, and only for an Allow for This Chat given since the last thing read ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md#side-effects-ask-once-read)).

A data source that runs a node ([layout-editor/layout-document.md](../layout-editor/layout-document.md#a-node-as-a-data-source)) always waits, since the agent's tools don't name it. Anything else isn't run. The widget says what waits, “Data runs “Send Mail” when you ask.”, with a Run button, and the timer stops asking.

- **Run is your own ask**, naming the workflow, so it runs as any of your runs does. A press that waits says nothing more, and an answer it sends goes as it would.
- **A saved widget shown by its key** runs as it does anywhere. So does a layout shown by your own workflow or the API rather than an agent's turn. The exception is when the agent gave it parameters: then it follows the agent's rule, since the agent chose what it's given. So does a saved widget nested in an agent's layout.

## Answering

A widget answers the agent through its interface ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#its-interface)), so a form the agent drew is filled in and sent.

Only the events the widget marks send, each of its own Events: a control's event you set off (a Button's Press, a field's Change), or a data source you ran finishing. A control's own events don't send otherwise, and a run by itself never does. So typing or a timer doesn't talk to the agent.

An event waits while a field it reads is wrong, such as an email that isn't one or a Required field left empty. The field says why ([layout-editor/components/controls.md](../layout-editor/components/controls.md#checking-whats-typed)).

- **What's sent** is the user's next message (`POST /api/chats/{id}/messages/{message}/widgets/{widget}/answer`, as Send is). It's the widget's and the event's names, then its outputs' values as JSON by their names: `[Widget: Order, Send]` over `{"Item": "Coffee"}`. The model reads it as any message. A widget with no outputs sends the names alone. While a reply is written it's refused, as Send is.
- **The message keeps** `answer`: the message and widget it answers, the event, and the widget's controls' values as they were, its own and those of the widgets inside it.
- **In the conversation,** the widget stays where it is, showing what was sent, greyed and out of reach, with "Answered: Send" and **Edit** under it. Your message is a line, "Answered “Order”", with its versions.
  - Edit opens the widget, as editing a message does. What it sends next is a new version of the answer, on a branch beside the old one ([Branches](chat-editor.md#branches)).
  - Cancel puts back what was sent.
  - Showing another version shows that one's answer.

## Keeping one

A widget an agent made for the chat can be kept as one of your widgets, to place on a dashboard, change in the Layout Editor or share. Its right-click, and the menu in its corner shown while the pointer's over it, offer:

- **Keep as Widget:** makes it a layout of yours (`POST /api/chats/{id}/messages/{message}/widgets/{widget}/keep`, and Keep Widget from Chat, a node in Chats), as Create Layout makes one, in the chat's project.
  - It's an undo step that deletes it. Kept already, the widget is given again, and that's no step.
  - The message names its key (`kept`) beside its own copy, and goes on showing the copy. So the chat stays as the agent made it, however the widget is changed later, or deleted.
  - Kept, the item says what it was kept as. Deleted, it can be kept again.
- **Mark as Asset** and **Open in Layout Editor:** keep it first, if it isn't yet, then mark the widget kept or open it.
