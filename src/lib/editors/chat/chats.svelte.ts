/* Chats (docs/ai/agents/chats.md) as the Chats and Chat editors see them: the list and each open
   chat (`OpenChat`, ./open-chat.svelte.ts), with the turn running in it followed live, and a Chat
   editor's state and showing chats there (./chat-space.svelte.ts). The tool
   calls waiting for the user's answer are in ./approvals.svelte.ts and the folders in
   ./folders.svelte.ts; this module re-exports both.

   A temporary chat is deleted when the last Chat editor in the window showing it moves on
   (docs/ai/agents/chats.md#temporary-chats). Renaming, pinning and filing chats, and every change
   to their folders, and showing another version of a message, are undo steps; deleting a chat asks
   first and isn't, nor is keeping a temporary chat. */

import { locale, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, mine, onDataChange } from '#lib/app/engine.svelte.ts';
import { failure } from '#lib/app/errors.ts';
import { NEAR } from '#lib/app/meaning.ts';
import { layout, shownAreas } from '#lib/app/layout.svelte.ts';
import { keptEditors } from '#lib/editors/dashboard/area-widgets.svelte.ts';
import { phoneAreas } from '#lib/app/phone/phone.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { OpenChat } from './open-chat.svelte.ts';
import { dropChatWidgets } from './chat-widgets.svelte.ts';
import type { ChatMessage, ChatSummary } from './types.ts';

export type * from './types.ts';
export { OpenChat } from './open-chat.svelte.ts';
export { chatSpace, chatsSpace, showChat, showChatInWorkspace, type ChatSpace, type ChatsSpace, type NewChat } from './chat-space.svelte.ts';
export { changeFolder, chatFolders, deleteFolder, loadFolders, newFolder } from './folders.svelte.ts';
export {
	answer, approvals, approvalsIn, approvalWorkflow, chatShown, goToApproval, loadApprovals
} from './approvals.svelte.ts';

// ── Requests ─────────────────────────────────────────────────────────────────

async function call<T>(method: string, path: string, body?: unknown, quiet = false): Promise<T | null> {
	return engineCall<T>(method, path, body, { quiet, record: 'chats' });
}

// ── The list ─────────────────────────────────────────────────────────────────

export const chatList = $state<{ chats: ChatSummary[]; total: number; loaded: boolean; error: string | null; changes: number }>({
	chats: [],
	total: 0,
	loaded: false,
	error: null,
	// Counts changes from anywhere, so lists know to read again.
	changes: 0
});

export interface ListRequest {
	search?: string;
	pinned?: boolean;
	agent?: string;
	limit?: number;
}

export async function listChats(req: ListRequest = {}): Promise<{ chats: ChatSummary[]; total: number } | null> {
	const q = new URLSearchParams();
	if (req.search) q.set('search', req.search);
	if (req.pinned) q.set('pinned', 'true');
	if (req.agent) q.set('agent', req.agent);
	q.set('limit', String(req.limit ?? 200));
	try {
		const res = await fetch(`/api/chats?${q}`);
		if (!res.ok) throw await failure(res);
		const body = (await res.json()) as { chats: ChatSummary[]; total: number };
		chatList.error = null;
		return body;
	} catch (e) {
		chatList.error = e instanceof Error ? e.message : String(e);
		return null;
	} finally {
		chatList.loaded = true;
	}
}

/** The chats found by meaning, best first, or none when the embedding model can't answer
 *  (docs/ai/context.md#search-by-meaning). JIG's own model isn't downloaded for this. */
export async function chatsByMeaning(search: string, agent = ''): Promise<ChatSummary[]> {
	const q = new URLSearchParams({ query: search, by: 'meaning', limit: '20', around: '0', within: String(NEAR), download: 'false' });
	if (agent) q.set('agent', agent);
	try {
		const res = await fetch(`/api/chats/search?${q}`);
		return res.ok ? ((await res.json()) as { chats: ChatSummary[] }).chats : [];
	} catch {
		return [];
	}
}

// ── Titles ───────────────────────────────────────────────────────────────────

/** A title, or null for a chat that's gone. */
const titles = $state<Record<string, string | null>>({});
const titles_asked = new Set<string>();

async function readTitle(id: string): Promise<void> {
	try {
		const res = await fetch(`/api/chats/${encodeURIComponent(id)}?limit=1`);
		if (res.status === 404) titles[id] = null;
		else if (res.ok) titles[id] = (await res.json()).title || '';
		else titles_asked.delete(id);
	} catch {
		titles_asked.delete(id);
	}
}

/** A chat's title, read the first time it's asked for, for what names a chat it may not have
    listed (a task's links and its work). */
export function chatTitle(id: string): string {
	if (!titles_asked.has(id)) {
		titles_asked.add(id);
		void readTitle(id);
	}
	const title = titles[id];
	return title === undefined ? t('A chat') : title === null ? t('A deleted chat') : title || t('New chat');
}

// ── Open chats ───────────────────────────────────────────────────────────────

// Not reactive: editors read the chat they show from a `$derived`, which mustn't change state.
// Each chat's own fields are.
const open = new Map<string, OpenChat>();

/** The open chat with this id, loading it the first time. */
export function chatFor(id: string): OpenChat {
	let c = open.get(id);
	if (!c) {
		// Made by the first editor to show it, and kept after that editor goes.
		c = unowned(() => new OpenChat(id));
		open.set(id, c);
		void c.load();
	}
	return c;
}

// ── Changes ──────────────────────────────────────────────────────────────────

const madeListeners = new Set<(made: ChatSummary) => void>();

/** Hear each chat this window makes (a Chats list selects the new chat it started). Gives what
    stops it. */
export function onChatMade(fn: (made: ChatSummary) => void): () => void {
	madeListeners.add(fn);
	return () => void madeListeners.delete(fn);
}

/** A new chat with an agent, shown by `onshow` (the editor asking for it). */
export async function newChat(agent: string, temporary = false): Promise<ChatSummary | null> {
	const made = await call<ChatSummary>('POST', '/api/chats', { agent, temporary });
	if (made) {
		chatList.changes++;
		for (const fn of madeListeners) fn(made);
	}
	return made;
}

export async function sendMessage(c: OpenChat, text: string, edit?: string, images: string[] = [], files: string[] = []): Promise<boolean> {
	const body = { text, ...(edit ? { edit } : {}), ...(images.length ? { images } : {}), ...(files.length ? { files } : {}) };
	return took(c, edit, await call<Sent>('POST', `/api/chats/${encodeURIComponent(c.id)}/send`, body));
}

/** Answer a widget a message shows with one of its events (docs/editors/chat/widgets.md#answering):
    its outputs' values sent as the user's next message, or with `edit` a new version of an earlier
    answer, and its controls' values kept with it. */
export async function answerWidget(
	c: OpenChat,
	message: string,
	widget: string,
	body: { event: string; values: Record<string, unknown>; controls: Record<string, Record<string, unknown>>; edit?: string }
): Promise<boolean> {
	const path = `/api/chats/${encodeURIComponent(c.id)}/messages/${encodeURIComponent(message)}/widgets/${encodeURIComponent(widget)}/answer`;
	return took(c, body.edit, await call<Sent>('POST', path, body));
}

type Sent = { run: string; reply_node: string | null; quiet?: string[]; message: ChatMessage; chat: ChatSummary };

/** A message sent: it's shown, in place of the one it's a new version of, and its turn followed. */
function took(c: OpenChat, edit: string | undefined, sent: Sent | null): boolean {
	if (!sent) return false;
	if (edit) {
		const i = c.messages.findIndex((m) => m.id === edit);
		if (i >= 0) c.messages = c.messages.slice(0, i);
	}
	c.messages = [...c.messages, sent.message];
	c.chat = { ...(c.chat ?? sent.chat), title: sent.chat.title };
	c.follow(sent.run, sent.reply_node, sent.quiet);
	return true;
}

/** Run the last turn again: its reply is replaced (chat runs never reuse cached results). */
export async function regenerate(c: OpenChat): Promise<void> {
	const last = [...c.messages].reverse().find((m) => m.role === 'user' && !m.summary);
	const sent = await call<Omit<Sent, 'chat'>>('POST', `/api/chats/${encodeURIComponent(c.id)}/regenerate`);
	if (!sent) return;
	if (last) c.messages = [...c.messages.slice(0, c.messages.indexOf(last)), sent.message];
	c.follow(sent.run, sent.reply_node, sent.quiet);
}

/** Show another version of a message, with what followed it when it was last shown
    (docs/ai/context.md#branches): an undo step that shows the one before again. */
export async function showVersion(c: OpenChat, branch: string): Promise<void> {
	const was = c.chat?.branch;
	if (!was || !(await patch(c.id, { branch }))) return;
	await c.load();
	const now = c.chat?.branch ?? branch;
	const show = async (b: string) => {
		if (await patch(c.id, { branch: b }, true)) await c.load();
	};
	history.push({ name: t('Show Version'), about: `chat:${c.id}`, undo: () => show(was), redo: () => show(now) });
}

export async function stopTurn(c: OpenChat): Promise<void> {
	await engineCall('POST', `/api/chats/${encodeURIComponent(c.id)}/stop`);
}

async function patch(id: string, body: Record<string, unknown>, quiet = false): Promise<ChatSummary | null> {
	return call<ChatSummary>('PATCH', `/api/chats/${encodeURIComponent(id)}`, body, quiet);
}

/** Rename, pin, switch agent, file in a folder, set how its picture is shown or the project its
    turns run in: an undo step that puts it back. */
export async function changeChat(chat: ChatSummary, change: Partial<Pick<ChatSummary, 'title' | 'pinned' | 'agent' | 'folder' | 'background_dim' | 'background_blur' | 'project'>>, name = t('Change Chat')): Promise<void> {
	const into = history.into;
	const before = Object.fromEntries(Object.keys(change).map((k) => [k, chat[k as keyof ChatSummary] ?? null]));
	const done = await patch(chat.id, change);
	if (!done) return;
	refreshChat(chat.id);
	history.push({
		name,
		about: `chat:${chat.id}`,
		undo: async () => void (await patch(chat.id, before, true)),
		redo: async () => void (await patch(chat.id, change, true))
	}, into);
}

/** A chat's own picture, to show behind it over its agent's (docs/editors/chat/chat-editor.md). */
export const chatPictureUrl = (chat: ChatSummary | null | undefined): string | undefined =>
	chat?.background ? `/api/chats/${encodeURIComponent(chat.id)}/pictures/${encodeURIComponent(chat.background)}` : undefined;

/** Copy a picture into the chat's folder and show it behind the chat, or with no path remove it
    (its agent's shows again): an undo step that puts the one before back. */
export async function setChatPicture(chat: ChatSummary, path: string | null): Promise<void> {
	const was = chat.background ?? null;
	const done = await call<ChatSummary>('PUT', `/api/chats/${encodeURIComponent(chat.id)}/picture`, { path });
	if (!done) return;
	refreshChat(chat.id);
	const now = done.background ?? null;
	history.push({
		name: path ? t('Set Chat Background') : t('Remove Chat Background'),
		about: `chat:${chat.id}`,
		undo: async () => void (await patch(chat.id, { background: was }, true)),
		redo: async () => void (await patch(chat.id, { background: now }, true))
	});
}

/** Keep a temporary chat: it becomes an ordinary one. */
export async function keepChat(chat: ChatSummary): Promise<void> {
	if (await patch(chat.id, { temporary: false })) refreshChat(chat.id);
}

/** Delete a chat and its messages. Not an undo step: the editor asks first. */
export async function deleteChat(id: string, quiet = false): Promise<boolean> {
	const done = await call('DELETE', `/api/chats/${encodeURIComponent(id)}`, undefined, quiet);
	if (done) {
		// It can't be undone, so neither can its changes before it: Undo would reach past it.
		history.forgetAbout(`chat:${id}`);
		open.get(id)?.endTurn();
		open.delete(id);
		dropChatWidgets(id);
		chatList.changes++;
	}
	return !!done;
}

function refreshChat(id: string): void {
	void open.get(id)?.load();
	chatList.changes++;
}

/** An area stopped showing a chat, or one made for it landed once it showed another (`made`). A
    temporary chat no Chat editor in the window shows any more is deleted
    (docs/ai/agents/chats.md#temporary-chats). */
export function released(id: string | null | undefined, made?: ChatSummary): void {
	if (!id) return;
	if (!(made ?? open.get(id)?.chat)?.temporary) return;
	// Areas in widgets count too, shown or kept for the session
	// (docs/editors/dashboard/placements.md#area-widgets), and a phone's tabs, shown or not
	// (docs/editors/window/phone.md).
	const holds = (a: { type: string; spaces: Record<string, unknown> }) => a.type === 'chat' && (a.spaces.chat as { chat?: string } | undefined)?.chat === id;
	const shown = layout.workspaces.some((ws) => shownAreas(ws).some(holds)) || keptEditors().some(holds) || phoneAreas().some(holds);
	if (!shown) void deleteChat(id, true);
}

// ── Following changes ────────────────────────────────────────────────────────

let pending: ReturnType<typeof setTimeout> | undefined;

onDataChange((c) => {
	if (c.what === '*') titles_asked.clear();
	else if (c.what === 'chats' && c.id && titles_asked.has(c.id)) void readTitle(c.id);
	if (c.what !== 'chats' && c.what !== '*' && c.what !== 'agents') return;
	// A reply saved is read at once, so the chat it ends a turn in takes messages again.
	if (c.what === 'chats' && c.action === 'replied' && c.id) void open.get(c.id)?.load();
	clearTimeout(pending);
	pending = setTimeout(() => {
		chatList.changes++;
		if (c.what === 'chats' && c.id) {
			const o = open.get(c.id);
			if (c.action === 'deleted' && o && !mine(c)) {
				o.endTurn();
				o.error = rpt('This chat was deleted.');
				o.chat = null;
				o.messages = [];
			} else void o?.load();
			if (c.action === 'deleted') dropChatWidgets(c.id);
		} else for (const o of open.values()) void o.load();
	}, 120);
});

/** A duration in whole seconds, as a turn's time counts up: "<1s", "12s", "2min 5s", in `Intl`'s units. */
export function secs(ms: number): string {
	const format = new Intl.DurationFormat(locale(), { style: 'narrow' });
	if (ms < 1000) return t('<{time}', { time: format.format({ seconds: 1 }) });
	const s = Math.round(ms / 1000);
	return format.format(s < 60 ? { seconds: s } : { minutes: Math.floor(s / 60), seconds: s % 60 });
}
