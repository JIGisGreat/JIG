# Chats and Chat

> Status: **Implemented** (`src/lib/editors/chat/`). **Planned:** tool and thinking toggles in the composer, duplicating chats.

**Chat** is the editor for talking to an agent: one conversation, with the **Chats list** as its toolbar. How chats and agents work underneath is in [ai/agents/README.md](../../ai/agents/README.md).

A chat is a conversation with one agent. You write in the composer at the bottom, and the agent's reply streams in above it. A reply can show pictures, files and widgets, and the agent can use tools, asking you first where it must. What it did on the way is in the sidebar, so the conversation stays readable.

The **Chats** editor, the list alone, is no longer offered ([window/editor-types.md](../window/editor-types.md)). An area saved with it still shows it, and a phone's Chat tab is one ([On a phone](chats-list.md#on-a-phone)).

Blender has nothing to copy for chats. So the Chats list and the conversation follow **Open WebUI** ([window/editor-types.md](../window/editor-types.md)), as JIG's agents follow its Workspace.

## Its pages

- [The Chats list](chats-list.md): how chats are listed, pinned and filed in folders, showing a chat, and Chat on a phone.
- [The Chat editor](chat-editor.md): the conversation and its background, the header, messages, versions and summaries, the sidebar, what the agent is doing, and the nodes.
- [The composer](composer.md): writing and sending, approvals, prompts, pictures and files, dictation, and replies read aloud.
- [Widgets in a chat](widgets.md): widgets an agent shows in its reply, what they may run, answering through one, and keeping one.
- The departures from Blender and from Open WebUI, and the open question, are below.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| A list editor that drives another | The Outliner selects objects for every editor | Chats shows the chat in the workspace's Chat editors, unless one is kept on its own | A conversation is read in one place; keeping one lets two be side by side |
| Organizing | Collections hold objects, and an object can be in several | A chat is in one folder at most, and pinned chats show only under Pinned | Folders are for filing conversations, as in Open WebUI; one place per chat keeps the list short and Up/Down predictable |

## Departures from Open WebUI

| What | Open WebUI | JIG | Why |
|---|---|---|---|
| Jump to the latest message | Its button shows whenever the view isn't at the bottom | Shown only once more than two screens up | A few lines up is a scroll away |
| Dictation | Voice input records, then writes the words when you stop | The words come as you speak, a piece at a time, and the whole is heard again when you stop | You see it's hearing you, and the second hearing, with the whole for context, settles the pieces' cut words |
| Old branches | Kept for good | Swept 30 days after they stop being shown, or kept until the chat is deleted | An edit is usually a correction; a chat edited often fills with versions nobody returns to |

A deliberate departure from Open WebUI goes here, with the reason.

## Open questions

- **Duplicating a chat** (review Q13): wanted. It could copy the messages, or point at the original up to where it was copied, keeping those messages if the original is deleted. Not built.
