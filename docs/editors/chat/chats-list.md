# The Chats list

> Status: **Implemented.**

The Chats list holds every chat, organized as Open WebUI's sidebar is. It's the Chat editor's toolbar (T), and the Chats editor's body where an area still shows one. This page covers the list, how a chat clicked there is shown, and Chat on a phone, where the list fills the screen.

## Chats

- **Header:** the [search and filter](../window/area-header.md#search-and-filter). Search covers titles and messages, once typing settles, and the filter shows one agent's chats. The Chat menu has New Chat, New Temporary Chat, New Folder, **Pinned Agents** (check the agents to pin), and the selected chat's or folder's actions.
- **At the top:** **New Chat** and **Temporary Chat** buttons. A new chat starts with the agent filtered on, or else the selected chat's, or else the first pinned agent, or else the first. Temporary chats aren't listed ([ai/agents/chats.md](../../ai/agents/chats.md#temporary-chats)).
- **Rows** are drawn like the Agents editor's ([agents.md](../agents.md#list-t), `ChatRow.svelte`):
  - the agent's avatar, with the loaded dot;
  - the title;
  - when it was last used: the time today, the weekday this week, or else the date;
  - the agent, or "answering…" while a turn runs.
- **Sections**, each folding away (the area remembers which):
  - **Pinned:** pinned chats.
  - **Agents:** pinned agents (`pinned` on the agent; Pin in Chats in the Agents editor, or Chat › Pinned Agents). A click starts a chat with one. Right-click for New Chat, New Temporary Chat, Edit Agent and Unpin.
  - **Folders:** folders the user makes, nested to any depth, with their folders then their chats inside. A chat is in one folder at most. Folders are kept in the database beside the chats (`chat_folder` records).
  - **Recent:** every other chat, newest first, under Today, Yesterday, Previous 7 Days, Previous 30 Days, then by month.

  Each chat shows once: pinned, or else in its folder, or else in Recent. Searching shows the matches as one list instead, the chats found by meaning after those found by words ([ai/context.md](../../ai/context.md#search-by-meaning)).
- **Filing by dragging:**
  - a chat onto a folder files it there, and unpins it;
  - a chat onto Pinned pins it;
  - a chat onto Recent takes it out of its folder and unpins it;
  - a folder onto another moves it inside, and onto Folders moves it to the top. A folder can't go inside itself.
- **Selecting several:** Ctrl+click, Shift+click, A and a box, as the File Browser's ([window/area-header.md](../window/area-header.md#selecting-many)); the one clicked last is shown. Right-click, the Chat menu, X and a drag then take every one selected: Pin or Unpin, Move to Folder, Add to and Remove from, and Delete *n* Chats. Each change is one undo step, and the delete is asked about once.
- **Keys and menus:**
  - Clicking a chat shows it ([below](#showing-a-chat)). Up and Down move through the chats shown.
  - Double-click or F2 renames a chat or folder. X or Delete deletes.
  - Right-click a chat for Pin, Rename, Move to Folder, Export as Markdown, **Add to** and **Remove from** (a project or collection, [library/projects.md](../../library/projects.md#collections)) and Delete.
  - Right-click a folder for New Folder Inside, Rename and Delete Folder.
- **Deleting** a chat asks first and can't be undone, so its undo steps from before (a rename, a pin, a picture) go with it, and Undo doesn't reach past the delete to them. A step over several chats (Pin or Move to Folder with many selected) goes with any one of them. Deleting a folder deletes no chats: what it held moves up a level, and undo brings the folder back with its chats and folders in it. Pinning, renaming, filing and every folder change are undo steps.
- **Export as Markdown** writes the chat to a `.md` file chosen in the file dialog: its title, then what you and the agent said, each under its name, and the widgets shown, by name, without tool traffic.

### Showing a chat

Clicking a chat shows it in this workspace's Chat editors that aren't kept on another chat, as the Resource Manager opens a workflow in the node editor. Clicking the one already selected does too. So it opens again once the Chat editor that had it is closed or shows another.

## On a phone

On a phone ([window/phone.md](../window/phone.md)), Chat is a tab, laid out as a phone's messaging apps are. The **Chats list** fills the screen: it's the Chats editor, with its search and filter in the header. A chat tapped there opens in its place, with its name in the header and **Back** to the list. Pressing the Chat tab again goes back to the list too. Anything opened from the chat (a workflow, a task) turns the tab, with Back as well.

- **The header** keeps to what fits: Back, the menus as one button (with Undo and Redo), the chat's browser and name, and the sidebar. Read Replies Aloud, the list and Keep This Chat Here are in the View menu. New Chat is in the Chat menu and at the top of the list.
- **The composer** stays above the on-screen keyboard, which hides the tab bar while it's up. Its buttons (Attach, Prompts, the microphone, the agent and Send) are big enough to tap. The message's text is at least 16px, so iOS doesn't zoom into it.
- **Dictating** needs a secure page, as it does anywhere. A phone reaching JIG by an address on the network over plain HTTP has no microphone. So the button is crossed out and says why, and says it again when pressed ([window/status-bar.md](../window/status-bar.md#dictation)).
- **The list is tapped through:** a tap opens a chat, the one shown last too, and selects nothing else. A chat is renamed in the chat's header or from its right-click (a long press), not by a double tap.
- **A temporary chat** is kept while any phone tab still shows it, as one in a workspace in the back is. Leaving it for the list deletes it.
