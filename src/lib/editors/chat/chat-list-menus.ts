/* The Chats list's menus and keys: a chat's, several chats', a folder's and a pinned agent's
   right-click, the Chat menu (a Chats editor's header), and the list's shortcuts, for one
   ChatListView. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { layout } from '#lib/app/layout.svelte.ts';
import { history, typing } from '#lib/app/undo.svelte.ts';
import { showAgent } from '#lib/editors/agents/show.ts';
import { agents, updateAgent, type AgentInfo } from './agents.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { chatItems as menuItems, folderChoices } from './chat-menu.ts';
import type { ChatListView } from './chat-list.svelte.ts';
import { changeChat, type ChatFolder, type ChatSummary } from './chats.svelte.ts';

export const chatItems = (cl: ChatListView, c: ChatSummary): MenuButtonItem[] =>
	menuItems(c, { rename: () => (cl.renaming = c.id), remove: () => (cl.confirm = c) });

/** Changes to every chat in `cs`, one undo step. */
const changeAll = (cs: ChatSummary[], change: Parameters<typeof changeChat>[1], name: string) =>
	void history.together(name, () => Promise.all(cs.map((c) => changeChat(c, change, name))));

/** What's done to several chats selected: each change one undo step. */
export function severalItems(cl: ChatListView): MenuButtonItem[] {
	const cs = cl.chosenChats;
	const unpinned = cs.filter((c) => !c.pinned);
	const folder = cs.every((c) => c.folder === cs[0]?.folder) ? cs[0]?.folder : undefined;
	return [
		unpinned.length
			? { id: 'pin', label: t('Pin'), icon: 'lucide:pin', onclick: () => changeAll(unpinned, { pinned: true }, t('Pin Chats')) }
			: { id: 'pin', label: t('Unpin'), icon: 'lucide:pin-off', onclick: () => changeAll(cs, { pinned: false }, t('Unpin Chats')) },
		{ id: 'move', label: t('Move to Folder'), icon: 'lucide:folder-input', children: folderChoices((id) => changeAll(cs.filter((c) => (c.folder ?? null) !== id), { folder: id }, id ? t('Move Chats to Folder') : t('Move Chats Out of Folder')), folder) },
		...collectionItems(cs.map((c) => `chat:${c.id}`), []),
		{ id: 'delete', label: t(['Delete {n} Chat', 'Delete {n} Chats'], { n: cs.length }), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, onclick: () => (cl.confirm_many = cs) }
	];
}

/** A chat's right-click: its own items, or every selected one's while several are. */
export const rowItems = (cl: ChatListView, c: ChatSummary): MenuButtonItem[] => (cl.pk.many && cl.pk.marked.has(c.id) ? severalItems(cl) : chatItems(cl, c));

export function folderItems(cl: ChatListView, f: ChatFolder): MenuButtonItem[] {
	return [
		{ id: 'new-folder', label: t('New Folder Inside'), icon: 'lucide:folder-plus', onclick: () => void cl.addFolder(f.id) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), onclick: () => (cl.renaming = `folder:${f.id}`) },
		{ id: 'delete', label: t('Delete Folder'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, description: tip('Its chats and folders move up a level'), onclick: () => cl.removeFolder(f) }
	];
}

export function agentItems(cl: ChatListView, a: AgentInfo): MenuButtonItem[] {
	return [
		{ id: 'chat', label: t('New Chat'), icon: 'lucide:message-square-plus', onclick: () => void cl.start(false, a.key) },
		{ id: 'temp', label: t('New Temporary Chat'), icon: 'lucide:message-square-dashed', onclick: () => void cl.start(true, a.key) },
		...(onWall() ? [] : [{ id: 'edit', label: t('Edit Agent'), icon: 'lucide:bot', separator: true, onclick: () => showAgent(a.key) }]),
		{ id: 'unpin', label: t('Unpin'), icon: 'lucide:pin-off', onclick: () => void updateAgent(a, { pinned: false }, t('Unpin Agent')) }
	];
}

/** The Chat menu's items: new chats and folders, pinned agents, and the selection's. */
export const chatMenu = (cl: ChatListView): MenuButtonItem[] => [
	{ id: 'new', label: t('New Chat'), icon: 'lucide:message-square-plus', onclick: () => void cl.start(false) },
	{ id: 'new-temp', label: t('New Temporary Chat'), icon: 'lucide:message-square-dashed', description: tip('Not listed, and deleted when you leave it'), onclick: () => void cl.start(true) },
	{ id: 'new-folder', label: t('New Folder'), icon: 'lucide:folder-plus', onclick: () => void cl.addFolder(cl.selectedFolder?.id ?? null) },
	{
		id: 'pin-agents',
		label: t('Pinned Agents'),
		icon: 'lucide:pin',
		disabled: !agents.list.length,
		children: agents.list.map((a) => ({
			id: a.key,
			label: a.name,
			icon: a.icon || 'lucide:bot',
			checked: a.pinned,
			onclick: () => void updateAgent(a, { pinned: !a.pinned }, a.pinned ? t('Unpin Agent') : t('Pin Agent'))
		}))
	},
	...(cl.pk.many ? severalItems(cl) : cl.selectedChat ? chatItems(cl, cl.selectedChat) : cl.selectedFolder ? folderItems(cl, cl.selectedFolder) : []).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
];

// ── Keys ─────────────────────────────────────────────────────────────────

/** The list's keys; in a Chat editor's toolbar, only while the pointer is over it (`inside`). */
export function keydown(cl: ChatListView, e: KeyboardEvent, inside: boolean): void {
	if (layout.hovered !== cl.area.id || !inside || typing(e) || cl.confirm || cl.confirm_many.length || e.ctrlKey || e.metaKey) return;
	const { space, selectedChat, selectedFolder, order } = cl;
	const key = e.key.toLowerCase();
	if (e.altKey) {
		if (key !== 'a') return;
		cl.pk.selectAll(false);
	} else if (key === 'a' && !e.shiftKey) cl.pk.selectAll(true);
	else if (key === 'x' || key === 'delete') {
		if (cl.pk.many) cl.confirm_many = cl.chosenChats;
		else if (selectedChat) cl.confirm = selectedChat;
		else if (selectedFolder) cl.removeFolder(selectedFolder);
		else return;
	} else if (key === 'f2' && (selectedChat || selectedFolder)) cl.renaming = space.selected;
	else if ((key === 'arrowdown' || key === 'arrowup') && order.length) {
		const i = order.findIndex((c) => c.id === space.selected);
		space.picked = [];
		cl.select(order[Math.min(order.length - 1, Math.max(0, i < 0 ? 0 : i + (key === 'arrowdown' ? 1 : -1)))]);
	} else return;
	e.preventDefault();
}
