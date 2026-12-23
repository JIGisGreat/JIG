/* The Contacts editor's menus and keys (docs/editors/contacts.md#keys): Contact (and a contact's
   right-click), View, an address book's and a group's right-click, and the keys, for one
   ContactsView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { setView, viewFor } from '#lib/app/interface.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import {
	books, createBook, deleteBook, deleteGroup, exportContacts, findBook, importContacts, syncBook, writableBooks,
	type AddressBookInfo, type Contact
} from './contacts.svelte.ts';
import type { ContactsView } from './contacts-view.svelte.ts';
import { showContactPage } from './contact-space.ts';

const VCF = ['.vcf', '.vcard'];

/** Import…: a `.vcf` file into the address book shown, or where new contacts go. */
export function importInto(cv: ContactsView, book = cv.home): void {
	const b = findBook(book);
	if (!b) return;
	chooseFile({
		title: t('Import Contacts into “{name}”', { name: b.name }), action: t('Import'), action_icon: 'lucide:import', mode: 'open', extensions: VCF,
		onpick: async (path) => {
			if (await importContacts(b.id, path)) await cv.load();
		}
	});
}

/** Export…: an address book's contacts, or the contacts given, to a `.vcf` file. */
export function exportTo(book: AddressBookInfo | null, list: Contact[] = []): void {
	if (!book && !list.length) return;
	const name = book?.name ?? (list.length === 1 ? list[0].name : t('Contacts'));
	chooseFile({
		title: book ? t('Export “{name}”', { name: book.name }) : t(['Export {n} Contact', 'Export {n} Contacts'], { n: list.length }),
		action: t('Export'), action_icon: 'lucide:upload', mode: 'save', extensions: VCF, extension: '.vcf', name: `${name || 'contacts'}.vcf`,
		onpick: async (path) => void (await exportContacts(path, book?.id ?? null, list.map((c) => c.id)))
	});
}

/** Add to Group's choices: the groups of the address books shown, and a new one. */
function groupChoices(cv: ContactsView, ids: string[]): MenuButtonItem[] {
	return [
		...cv.groups.map((g) => ({ id: `g:${g.name}`, label: g.name, icon: 'lucide:tag', onclick: () => void cv.addTo(ids, g.name) })),
		{ id: 'new-group', label: t('New Group…'), icon: 'lucide:plus', separator: cv.groups.length > 0, onclick: () => newGroup(cv, ids) }
	];
}

/** New Group: its name typed in the address books' panel, for these contacts. */
export function newGroup(cv: ContactsView, ids: string[]): void {
	cv.space.books = true;
	cv.naming = ids;
}

/** What acts on the contact `c` (or every selected one, while several are). */
function contactItems(cv: ContactsView, c: Contact | undefined): MenuButtonItem[] {
	const list = cv.pk.many ? cv.chosen : c ? [c] : [];
	const changeable = list.filter((x) => !findBook(x.address_book)?.read_only);
	const n = list.length;
	const several = n > 1;
	return [
		...(onWall() ? [] : [{ id: 'open', label: t('Open in Contact Editor'), icon: 'lucide:square-user', disabled: n !== 1, onclick: () => list[0] && void showContactPage(list[0].id) }]),
		{ id: 'duplicate', separator: true, label: several ? t(['Duplicate {n} Contact', 'Duplicate {n} Contacts'], { n }) : t('Duplicate'), icon: 'lucide:copy', keys: t('Ctrl+D', null, 'key'), disabled: !n, onclick: () => void cv.duplicate(list) },
		{ id: 'group', label: t('Add to Group'), icon: 'lucide:tag', disabled: !changeable.length, children: groupChoices(cv, changeable.map((x) => x.id)) },
		...(cv.space.group
			? [{ id: 'ungroup', label: t('Remove from “{name}”', { name: cv.space.group }), icon: 'lucide:tag', disabled: !changeable.length, onclick: () => void cv.takeOut(changeable.map((x) => x.id)) }]
			: []),
		{
			id: 'move', label: t('Move to'), icon: 'lucide:book-user', disabled: !changeable.length || writableBooks().length < 2,
			children: writableBooks().map((b) => ({ id: b.id, label: b.name, icon: b.icon ?? 'lucide:book-user', disabled: changeable.every((x) => x.address_book === b.id), onclick: () => void cv.moveTo(changeable.map((x) => x.id), b.id) }))
		},
		{ id: 'export', label: several ? t(['Export {n} Contact…', 'Export {n} Contacts…'], { n }) : t('Export…'), icon: 'lucide:upload', disabled: !n, onclick: () => exportTo(null, list) },
		{
			id: 'delete', label: several ? t(['Delete {n} Contact', 'Delete {n} Contacts'], { n }) : t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'),
			separator: true, disabled: !changeable.length, onclick: () => void cv.remove(list)
		}
	];
}

export const contactMenu = (cv: ContactsView): MenuButtonItem[] => [
	{ id: 'new', label: t('New Contact'), icon: 'lucide:user-plus', keys: t('C', null, 'key'), disabled: !cv.home && books.loaded && !!books.list.length, onclick: () => void cv.make() },
	...contactItems(cv, cv.detail ?? undefined).map((x, n) => (n === 0 ? { ...x, separator: true } : x)),
	{ id: 'import', label: t('Import…'), icon: 'lucide:import', separator: true, disabled: !cv.home, onclick: () => importInto(cv) }
];

export function viewMenu(cv: ContactsView): MenuButtonItem[] {
	const { space, area } = cv;
	return [
		{ id: 'books', label: t('Address Books'), keys: t('T', null, 'key'), checked: space.books, onclick: () => (space.books = !space.books) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		{ id: 'as-list', label: t('As a List'), icon: 'lucide:list', separator: true, checked: cv.display === 'list', onclick: () => setView(area, 'display', 'list') },
		{ id: 'as-cards', label: t('As Cards'), icon: 'lucide:layout-grid', checked: cv.display === 'cards', onclick: () => setView(area, 'display', 'cards') },
		{ id: 'backgrounds', label: t('Card Backgrounds'), checked: cv.card_backgrounds, disabled: cv.display !== 'cards', onclick: () => setView(area, 'backgrounds', !cv.card_backgrounds) },
		{ id: 'group', label: t('Group By'), icon: 'lucide:rows-3', children: groupItems(cv) },
		{
			id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', separator: true,
			description: tip('Sync the accounts’ address books shown now'),
			onclick: () => {
				for (const b of cv.scoped) if (b.kind === 'account' && cv.ids.includes(b.id)) void syncBook(b.id);
			}
		},
		{ id: 'new-book', label: t('New Address Book'), icon: 'lucide:book-plus', description: tip('An address book of your own, kept in JIG'), onclick: () => void newBook(cv) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

/** View › Group By: how the contacts are put in sections, the area's own (docs/editors/contacts.md#grouped-and-as-cards). */
function groupItems(cv: ContactsView): MenuButtonItem[] {
	const by = viewFor(cv.area, 'contacts').group;
	const set = (v: string) => () => setView(cv.area, 'group', v);
	return [
		{ id: 'none', label: t('None'), checked: by === 'none', onclick: set('none') },
		{ id: 'letter', label: t('First Letter'), checked: by === 'letter', onclick: set('letter') },
		{ id: 'organization', label: t('Organization'), checked: by === 'organization', onclick: set('organization') },
		{
			id: 'book', label: t('Address Book'), checked: by === 'book', onclick: set('book'),
			description: cv.space.book ? tip('While All Contacts is shown') : undefined
		}
	];
}

export async function newBook(cv: ContactsView): Promise<void> {
	cv.space.books = true;
	const made = await createBook();
	if (!made) return;
	cv.show(made.id);
	cv.renaming = `book:${made.id}`;
}

/** An address book's right-click (docs/editors/contacts.md#layout). */
export function bookContext(cv: ContactsView, b: AddressBookInfo, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	openContextMenu(e.clientX, e.clientY, [
		{ id: 'new', label: t('New Address Book'), icon: 'lucide:book-plus', onclick: () => void newBook(cv) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', separator: true, onclick: () => (cv.renaming = `book:${b.id}`) },
		{ id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', onclick: () => (cv.icon_for = b.id) },
		{ id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', disabled: b.kind === 'local', description: b.kind === 'local' ? tip('An address book of your own has nothing to sync') : undefined, onclick: () => void syncBook(b.id) },
		{ id: 'import', label: t('Import…'), icon: 'lucide:import', separator: true, disabled: b.read_only, onclick: () => importInto(cv, b.id) },
		{ id: 'export', label: t('Export…'), icon: 'lucide:upload', disabled: !b.contacts, onclick: () => exportTo(b) },
		...collectionItems([b.key], []),
		b.kind === 'account'
			? { id: 'delete', label: t('Remove from JIG'), icon: 'lucide:trash-2', separator: true, description: tip('Kept on its server, and not added again until Preferences › Connections › Accounts shows it'), onclick: () => void deleteBook(b.id) }
			: { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, description: tip(['With its {n} contact', 'With its {n} contacts'], { n: b.contacts }), onclick: () => void deleteBook(b.id) }
	], b.name);
}

/** A group's right-click: renamed or deleted in the address books shown. */
export function groupContext(cv: ContactsView, name: string, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	const locked = cv.ids.every((id) => findBook(id)?.read_only);
	openContextMenu(e.clientX, e.clientY, [
		{ id: 'new', label: t('New Group…'), icon: 'lucide:plus', disabled: !cv.chosen.length, description: tip('A group of the contacts selected'), onclick: () => newGroup(cv, cv.chosen.map((c) => c.id)) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', separator: true, disabled: locked, onclick: () => (cv.renaming = `group:${name}`) },
		{
			id: 'delete', label: t('Delete Group'), icon: 'lucide:trash-2', separator: true, disabled: locked, description: tip('Its contacts stay, out of the group'),
			onclick: async () => {
				if (cv.space.group === name) cv.space.group = '';
				if (await deleteGroup(name, cv.ids)) await cv.load();
			}
		}
	], name);
}

/** A contact's right-click: its own, or every selected one's while several are. */
export function contactContext(cv: ContactsView, c: Contact, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	cv.pk.under(c.id);
	const title = cv.pk.many ? t(['{n} contact', '{n} contacts'], { n: cv.chosen.length }) : c.name || t('(No name)');
	openContextMenu(e.clientX, e.clientY, contactItems(cv, cv.pk.many ? undefined : c), title);
}

export function keydown(cv: ContactsView, e: KeyboardEvent, search: () => void): void {
	if (layout.hovered !== cv.area.id || typing(e)) return;
	const { space } = cv;
	const key = e.key.toLowerCase();
	if (e.ctrlKey || e.metaKey) {
		if (key !== 'd' || e.shiftKey || e.altKey) return;
		void cv.duplicate();
	} else if (e.altKey) {
		if (key !== 'a') return;
		cv.pk.selectAll(false);
	} else if (e.shiftKey) return;
	else if (key === 'a') cv.pk.selectAll(true);
	else if (key === 'n') space.sidebar = !space.sidebar;
	else if (key === 't') space.books = !space.books;
	else if (cv.display === 'cards' && (key === 'arrowdown' || key === 'arrowup')) cv.stepRow(key === 'arrowdown' ? 1 : -1);
	else if (cv.display === 'cards' && (key === 'arrowright' || key === 'arrowleft')) cv.step(key === 'arrowright' ? 1 : -1);
	else if (key === 'j' || key === 'arrowdown') cv.step(1);
	else if (key === 'k' || key === 'arrowup') cv.step(-1);
	else if (key === 'c') void cv.make();
	else if (key === '/') search();
	else if (key === 'x' || key === 'delete') void cv.remove();
	else return;
	e.preventDefault();
}
