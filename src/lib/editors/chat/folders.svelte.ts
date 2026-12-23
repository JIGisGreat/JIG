/* Chat folders (./chats.svelte.ts): every change an undo step; a folder's delete is undone by
   making it again with its id and putting back what it held. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { chatList } from './chats.svelte.ts';
import type { ChatFolder } from './types.ts';

const call = <T>(method: string, path: string, body?: unknown, quiet = false) => engineCall<T>(method, path, body, { quiet, record: 'chats' });

export const chatFolders = $state<{ list: ChatFolder[]; loaded: boolean }>({ list: [], loaded: false });

export async function loadFolders(): Promise<void> {
	try {
		const res = await fetch('/api/chat-folders');
		if (res.ok) chatFolders.list = ((await res.json()) as { folders: ChatFolder[] }).folders;
	} catch {
		/* the engine is away */
	} finally {
		chatFolders.loaded = true;
	}
}

const folderPath = (id: string) => `/api/chat-folders/${encodeURIComponent(id)}`;

/** A new folder, inside `parent`; undo deletes it, redo brings it back with its id. */
export async function newFolder(name: string, parent: string | null): Promise<ChatFolder | null> {
	const made = await call<ChatFolder>('POST', '/api/chat-folders', { name, parent: parent ?? '' });
	if (!made) return null;
	await loadFolders();
	history.push({
		name: t('New Chat Folder'),
		undo: async () => void (await call('DELETE', folderPath(made.id), undefined, true)),
		redo: async () => void (await call('POST', '/api/chat-folders', { name: made.name, parent: made.parent ?? '', id: made.id }, true))
	});
	return made;
}

/** Rename or move a folder (`parent` null for the top). */
export async function changeFolder(f: ChatFolder, change: Partial<Pick<ChatFolder, 'name' | 'parent'>>, name = t('Change Chat Folder')): Promise<void> {
	const before = Object.fromEntries(Object.keys(change).map((k) => [k, f[k as keyof ChatFolder]]));
	if (!(await call('PATCH', folderPath(f.id), change))) return;
	await loadFolders();
	history.push({
		name,
		undo: async () => void (await call('PATCH', folderPath(f.id), before, true)),
		redo: async () => void (await call('PATCH', folderPath(f.id), change, true))
	});
}

/** Delete a folder: what it held moves to its parent. Undo brings it back with its id and puts
    its chats and folders back in it. */
export async function deleteFolder(f: ChatFolder): Promise<void> {
	if (!(await history.mayDelete(f.name))) return;
	const gone = await call<ChatFolder & { chats: string[]; folders: string[] }>('DELETE', folderPath(f.id));
	if (!gone) return;
	await loadFolders();
	chatList.changes++;
	history.push({
		name: t('Delete Chat Folder'),
		deletes: true,
		undo: async () => {
			await call('POST', '/api/chat-folders', { name: gone.name, parent: gone.parent ?? '', id: gone.id }, true);
			for (const c of gone.chats) await call('PATCH', `/api/chats/${encodeURIComponent(c)}`, { folder: gone.id }, true);
			for (const sub of gone.folders) await call('PATCH', folderPath(sub), { parent: gone.id }, true);
		},
		redo: async () => void (await call('DELETE', folderPath(f.id), undefined, true))
	});
}

onDataChange((c) => {
	if (c.what === 'chat_folders' || c.what === '*') void loadFolders();
});
