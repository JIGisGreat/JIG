/* A Chat editor area's state, and showing a chat, or a new one not saved yet, in the window's Chat
   editors (docs/editors/chat/chat-editor.md). Re-exported by ./chats.svelte.ts. */

import { activeWorkspace, layout, space, workspaceAreas, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { areasOf, takeArea } from '#lib/app/open-editor.svelte.ts';
import { onPhone } from '#lib/app/phone/phone.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

// ── Chat editors ─────────────────────────────────────────────────────────────

/** A Chat editor area's state. */
export interface ChatSpace extends Record<string, unknown> {
	chat: string | null;
	sidebar: boolean;
	/** Pinned to its chat: selecting one in a Chats editor doesn't change it. */
	pinned: boolean;
	/** The turn the sidebar shows, by its reply's message id; null for the latest. */
	turn: string | null;
	/** The message being written, kept with the area, and the pictures and files going with it
	    (paths, docs/editors/chat/composer.md#files). */
	draft: string;
	pictures?: string[];
	files?: string[];
	/** The agent new chats here start with. */
	agent: string | null;
	/** With no chat shown, the new one its first message makes is temporary (New Temporary Chat):
	    a new chat isn't saved until then (docs/editors/chat/chat-editor.md). */
	temporary?: boolean;
	/** The Chats list beside the chat (T, docs/editors/chat/chat-editor.md). */
	list: boolean;
	/** Read Replies Aloud: each reply read as it comes
	 * (docs/editors/chat/composer.md#reading-aloud). */
	read_aloud?: boolean;
}

export function chatSpace(area: AreaLeaf): ChatSpace {
	// Areas from before the list keep it closed: they were beside a Chats editor (ca5c).
	const before = !!area.spaces.chat && !('list' in area.spaces.chat);
	const sp = space<ChatSpace>(area, 'chat', () => ({ chat: null, sidebar: false, pinned: false, turn: null, draft: '', agent: null, list: true }));
	if (before) sp.list = false;
	return sp;
}

/** The Chats list's state (`ChatList.svelte`), the Chats editor's and a Chat editor's list's alike. */
export interface ChatsSpace extends Record<string, unknown> {
	/** The selected chat's id (the one shown), or `folder:<id>`. */
	selected: string | null;
	/** Every chat selected, while it holds the one shown (`shownWith`, app/select-many.ts). */
	picked?:  string[];
	search:   string;
	/** `all`, or an agent's key. */
	filter:   string;
	/** Sections folded away: `pinned`, `agents`, `folders`, `recent`. */
	closed:   string[];
	/** Folders shown open. */
	open:     string[];
	/** In a project, what's outside it too (docs/library/projects.md#being-in-a-project). */
	all_projects?: boolean;
}

export function chatsSpace(area: AreaLeaf): ChatsSpace {
	const sp = space<ChatsSpace>(area, 'chats', () => ({ selected: null, search: '', filter: 'all', closed: [], open: [] }));
	if (sp.filter === 'pinned') sp.filter = 'all';
	return sp;
}

/** Show a chat in this workspace's Chat editors that aren't pinned to another, as the Resource
    Manager opens a workflow in the node editor; when there are none, in one opened as
    Preferences › Interface says (docs/editors/window/editor-types.md#opening-editors). */
export async function showChat(id: string | NewChat): Promise<void> {
	let shown = false;
	for (const a of areasOf('chat')) {
		const sp = chatSpace(a);
		if (sp.pinned && sp.chat && sp.chat !== id) continue;
		showIn(sp, id);
		shown = true;
		if (typeof id !== 'string') return; // a new chat in one area, not every one
	}
	if (shown) return;
	const made = await takeArea('chat');
	if (made) showIn(chatSpace(made), id);
}

/** A new chat, shown with its agent but not saved until its first message is sent, so a New Chat
    left empty leaves nothing behind (docs/editors/chat/chat-editor.md). */
export interface NewChat {
	agent: string;
	temporary?: boolean;
}

function showIn(sp: ChatSpace, what: string | NewChat): void {
	if (typeof what === 'string') {
		sp.chat = what;
		return;
	}
	sp.chat = null;
	sp.agent = what.agent;
	sp.temporary = !!what.temporary;
}

/** Chat with It (docs/editors/agents.md#list-t): a chat shown in a workspace with a Chat
    editor, where its reply and steps have room. The workspace in front, if it has one; else the
    one JIG ships as Chat (a tab from before it was a saved workspace by its id), or another tiled
    one with a Chat editor, brought to the front; else as `showChat` shows it. */
export async function showChatInWorkspace(id: string | NewChat): Promise<void> {
	const has = (ws: (typeof layout.workspaces)[number]) => !ws.home && workspaceAreas(ws).some((a) => a.type === 'chat');
	const front = activeWorkspace();
	if (!onPhone() && !onWall() && !(front && has(front))) {
		const withChat = layout.workspaces.filter(has);
		const chat = withChat.find((w) => w.saved === 'workspace:ws-chat' || w.id === 'ws-chat') ?? withChat.find((w) => !w.canvas);
		if (chat) layout.active = chat.id;
	}
	await showChat(id);
}
