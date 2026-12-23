/* A chat's right-click items, as the Chats list offers them and the Chat editor's browser does
   too (docs/editors/chat/chats-list.md): Pin, Rename, Move to Folder, Export as Markdown, Delete.
   */

import { message } from '#lib/app/errors.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, report } from '#lib/app/engine.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import { writeText } from '#lib/editors/files/files.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { changeChat, chatFolders, type ChatFolder, type ChatSummary } from './chats.svelte.ts';

/** The chat as Markdown, to a file: the engine's (Get Chat's Markdown), written as Save Text does. */
export function exportChat(c: ChatSummary): void {
	chooseFile({
		title: t('Export Chat'),
		action: t('Export'),
		action_icon: 'lucide:upload',
		mode: 'save',
		name: `${(c.title || newName('Chat')).replace(/[\\/:*?"<>|]/g, '')}.md`,
		extensions: ['.md'],
		extension: '.md',
		onpick: async (path) => {
			const got = await engineCall<{ text: string }>('GET', `/api/chats/${encodeURIComponent(c.id)}/markdown`);
			if (!got) return;
			try {
				const done = await writeText(path, got.text);
				report('info', rpt('Exported the chat to {path}', { path: done.path }));
			} catch (e) {
				report('error', rpt("Couldn't export the chat: {error}", { error: message(e) }));
			}
		}
	});
}

/** Folders as a menu, indented by depth, for Move to Folder. */
export function folderChoices(pick: (id: string | null) => void, current: string | null | undefined): MenuButtonItem[] {
	const folders = chatFolders.list;
	const ids = new Set(folders.map((f) => f.id));
	const rows: { f: ChatFolder; depth: number }[] = [];
	const stack = folders.filter((f) => !f.parent || !ids.has(f.parent)).sort((a, b) => b.name.localeCompare(a.name)).map((f) => ({ f, depth: 0 }));
	while (stack.length) {
		const r = stack.pop()!;
		rows.push(r);
		stack.push(...folders.filter((x) => x.parent === r.f.id).sort((a, b) => b.name.localeCompare(a.name)).map((f) => ({ f, depth: r.depth + 1 })));
	}
	return [
		{ id: 'none', label: t('No Folder'), icon: 'lucide:folder-x', checked: !current, onclick: () => pick(null) },
		...rows.map((r, i) => ({
			id: r.f.id,
			label: `${'  '.repeat(r.depth)}${r.f.name}`,
			icon: 'lucide:folder',
			checked: current === r.f.id,
			separator: i === 0,
			onclick: () => pick(r.f.id)
		}))
	];
}

/** A chat's items. Deleting asks first, in the dialog of whoever offers them; Rename is left out
    where it's offered another way (a browser's, which renames in the header). */
export function chatItems(c: ChatSummary, on: { rename?: () => void; remove: () => void }): MenuButtonItem[] {
	return [
		{ id: 'pin', label: c.pinned ? t('Unpin') : t('Pin'), icon: 'lucide:pin', onclick: () => void changeChat(c, { pinned: !c.pinned }, c.pinned ? t('Unpin Chat') : t('Pin Chat')) },
		...(on.rename ? [{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), onclick: on.rename }] : []),
		{ id: 'move', label: t('Move to Folder'), icon: 'lucide:folder-input', children: folderChoices((id) => void changeChat(c, { folder: id }, id ? t('Move Chat to Folder') : t('Move Chat Out of Folder')), c.folder) },
		{ id: 'export', label: t('Export as Markdown…'), icon: 'lucide:upload', onclick: () => exportChat(c) },
		...collectionItems([`chat:${c.id}`], []),
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, onclick: on.remove }
	];
}
