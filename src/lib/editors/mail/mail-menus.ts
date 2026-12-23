/* The Mail editor's menus and keys (docs/editors/mail.md#keys): Message (and a message's
   right-click), View, a folder's right-click, and the keys, for one MailView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import { deleteFolder, folderKey, folderOf, folders, saveAttachments, syncMail, type MailFolder, type MailMessage } from './mail.svelte.ts';
import type { MailView } from './mail-view.svelte.ts';

/** Save Attachments…: a message's attachments, or the one named, into a folder picked. */
export function saveTo(id: string, names: string[] = []): void {
	chooseFile({
		title: names.length === 1 ? t('Save “{name}”', { name: names[0] }) : t('Save Attachments'),
		action: t('Save'), action_icon: 'lucide:download', mode: 'folder',
		onpick: (path) => void saveAttachments(id, path, names)
	});
}

/** Move to's choices: the folders of the messages' account. */
function moveChoices(mv: MailView, list: MailMessage[]): MenuButtonItem[] {
	const account = list[0]?.account;
	return folders.list
		.filter((f) => f.account === account && f.selectable)
		.map((f) => ({ id: folderKey(f), label: f.path, icon: folderIcon(f), disabled: list.every((m) => m.folder === f.id), onclick: () => void mv.moveTo(list, f.account, f.id) }));
}

/** A message in its account's Drafts, which is written on rather than read. */
export const isDraft = (m: MailMessage) => m.draft || folderOf(m.account, 'drafts')?.id === m.folder;

/** A folder's icon, by its role. */
export const folderIcon = (f: Pick<MailFolder, 'role'>) =>
	({ inbox: 'lucide:inbox', drafts: 'lucide:file-pen', sent: 'lucide:send', archive: 'lucide:archive', junk: 'lucide:shield-alert', trash: 'lucide:trash-2' })[f.role ?? ''] ?? 'lucide:folder';

/** What acts on the message `m` (or every selected one, while several are). */
export function messageItems(mv: MailView, m: MailMessage | undefined): MenuButtonItem[] {
	const list = mv.pk.many ? mv.chosen : m ? [m] : [];
	const n = list.length;
	const one = n === 1 ? list[0] : undefined;
	const accounts = new Set(list.map((x) => x.account));
	const read = n > 0 && list.every((x) => x.read);
	const flagged = n > 0 && list.every((x) => x.flagged);
	const draft = !!one && isDraft(one);
	const writing = [
		{ id: 'new', label: t('New Message'), icon: 'lucide:square-pen', keys: t('C', null, 'key'), disabled: !folders.list.length, onclick: () => mv.compose() },
		...(draft
			? [{ id: 'edit', label: t('Edit Draft'), icon: 'lucide:file-pen', keys: t('Enter', null, 'key'), onclick: () => one && void mv.editDraft(one.id) }]
			: [
					{ id: 'reply', label: t('Reply'), icon: 'lucide:reply', keys: t('R', null, 'key'), disabled: !one, onclick: () => void mv.answer('reply') },
					{ id: 'reply-all', label: t('Reply All'), icon: 'lucide:reply-all', keys: t('Shift+R', null, 'key'), disabled: !one, onclick: () => void mv.answer('all') },
					{ id: 'forward', label: t('Forward'), icon: 'lucide:forward', keys: t('F', null, 'key'), disabled: !one, onclick: () => void mv.answer('forward') }
				])
	];
	return [
		...writing,
		{ id: 'read', separator: true, label: read ? t('Mark as Unread') : t('Mark as Read'), icon: read ? 'lucide:mail' : 'lucide:mail-open', keys: t('M', null, 'key'), disabled: !n, onclick: () => void mv.toggleRead(list) },
		{ id: 'flag', label: flagged ? t('Remove Flag') : t('Flag'), icon: 'lucide:flag', keys: t('S', null, 'key'), disabled: !n, onclick: () => void mv.toggleFlag(list) },
		{ id: 'archive', label: t('Archive'), icon: 'lucide:archive', keys: t('E', null, 'key'), separator: true, disabled: !n, onclick: () => void mv.archive(list) },
		{
			id: 'move', label: t('Move to'), icon: 'lucide:folder-input', disabled: accounts.size !== 1,
			description: accounts.size > 1 ? tip('Messages of one account at a time') : undefined, children: moveChoices(mv, list)
		},
		{ id: 'junk', label: t('Junk'), icon: 'lucide:shield-alert', disabled: !n, onclick: () => void mv.junk(list) },
		{
			id: 'save', label: t('Save Attachments…'), icon: 'lucide:paperclip', separator: true, disabled: !one?.attachments.length,
			onclick: () => one && saveTo(one.id)
		},
		{ id: 'delete', label: n > 1 ? t(['Delete {n} Message', 'Delete {n} Messages'], { n }) : t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !n, onclick: () => mv.remove(list) }
	];
}

export const messageMenu = (mv: MailView): MenuButtonItem[] => messageItems(mv, mv.by_id.get(mv.space.selected ?? ''));

/** New Folder: its name typed in the folders' panel, in the folder shown's account (inside it
    when `inside`), else the first account's. */
export function newFolder(mv: MailView, inside?: MailFolder): void {
	const account = inside?.account ?? mv.folder?.account ?? folders.list[0]?.account;
	if (!account) return;
	mv.space.folders = true;
	mv.naming = inside ? folderKey(inside) : `account:${account}`;
}

export function viewMenu(mv: MailView): MenuButtonItem[] {
	const { space, area, detail } = mv;
	const shown = !!detail && mv.pictures.includes(detail.id);
	return [
		{ id: 'folders', label: t('Folders'), keys: t('T', null, 'key'), checked: space.folders, onclick: () => (space.folders = !space.folders) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		{
			id: 'pictures', label: t('Show Pictures'), icon: 'lucide:image', separator: true, checked: shown, disabled: !detail?.web_pictures,
			description: tip("Pictures from the web in the message open: loading one tells its sender you've read it"),
			onclick: () => detail && (mv.pictures = shown ? mv.pictures.filter((x) => x !== detail.id) : [...mv.pictures, detail.id])
		},
		{
			id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', separator: true, description: tip('Sync the account of the folder shown now, or every account'),
			onclick: () => void syncMail(mv.folder?.account ?? '')
		},
		{ id: 'new-folder', label: t('New Folder'), icon: 'lucide:folder-plus', disabled: !folders.list.length, onclick: () => newFolder(mv) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

/** A folder's right-click (docs/editors/mail.md#layout). */
export function folderContext(mv: MailView, f: MailFolder, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	const inbox = f.role === 'inbox';
	const items: MenuButtonItem[] = [
		{ id: 'new', label: t('New Folder'), icon: 'lucide:folder-plus', description: tip('A folder inside this one'), onclick: () => newFolder(mv, f) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', separator: true, disabled: inbox, onclick: () => (mv.renaming = folderKey(f)) },
		{ id: 'read', label: t('Mark All as Read'), icon: 'lucide:mail-open', disabled: !f.unread, onclick: () => void mv.markAllRead(f) },
		{ id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', disabled: !f.selectable, onclick: () => void syncMail(f.account, f.id) }
	];
	if (f.role === 'trash' || f.role === 'junk')
		items.push({
			id: 'empty', label: f.role === 'trash' ? t('Empty Trash') : t('Empty Junk'), icon: 'lucide:eraser', separator: true, disabled: !f.messages,
			description: f.role === 'junk' ? tip('Its messages go to the Trash') : undefined, onclick: () => void mv.empty(f)
		});
	items.push({
		id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: inbox,
		onclick: () =>
			(mv.asking = {
				title: t('Delete the folder “{name}”?', { name: f.path }),
				description: tip(["Its {n} message is deleted from the server with it. This can't be undone.", "Its {n} messages are deleted from the server with it. This can't be undone."], { n: f.messages }),
				label: t('Delete'),
				go: async () => {
					if (mv.space.folder === folderKey(f)) mv.show('');
					await deleteFolder(f);
				}
			})
	});
	openContextMenu(e.clientX, e.clientY, items, f.path);
}

/** A message's right-click: its own, or every selected one's while several are. */
export function messageContext(mv: MailView, m: MailMessage, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	mv.pk.under(m.id);
	const title = mv.pk.many ? t(['{n} message', '{n} messages'], { n: mv.chosen.length }) : m.subject || t('(No subject)');
	openContextMenu(e.clientX, e.clientY, messageItems(mv, mv.pk.many ? undefined : m), title);
}

export function keydown(mv: MailView, e: KeyboardEvent, search: () => void): void {
	if (layout.hovered !== mv.area.id || typing(e)) return;
	const { space } = mv;
	const key = e.key.toLowerCase();
	if (e.ctrlKey || e.metaKey) return;
	if (e.altKey) {
		if (key !== 'a') return;
		mv.pk.selectAll(false);
	} else if (e.shiftKey) {
		if (key !== 'r') return;
		void mv.answer('all');
	} else if (key === 'c') mv.compose();
	else if (key === 'r') void mv.answer('reply');
	else if (key === 'f') void mv.answer('forward');
	else if (key === 'enter') {
		const m = mv.by_id.get(space.selected ?? '');
		if (!m || mv.pk.many || !isDraft(m)) return;
		void mv.editDraft(m.id);
	}
	else if (key === 'a') mv.pk.selectAll(true);
	else if (key === 'n') space.sidebar = !space.sidebar;
	else if (key === 't') space.folders = !space.folders;
	else if (key === 'j' || key === 'arrowdown') mv.step(1);
	else if (key === 'k' || key === 'arrowup') mv.step(-1);
	else if (key === 'm') void mv.toggleRead();
	else if (key === 's') void mv.toggleFlag();
	else if (key === 'e') void mv.archive();
	else if (key === '/') search();
	else if (key === 'x' || key === 'delete') mv.remove();
	else return;
	e.preventDefault();
}
