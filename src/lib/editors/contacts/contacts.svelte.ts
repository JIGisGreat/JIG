/* Address books and their contacts (docs/communication/contacts.md), as the engine has them:
   the address books shared by every Contacts editor and followed through `changed`
   announcements, and requests for contacts, which an editor asks for as it shows them (there can
   be thousands). Changes made here are undo steps (docs/editors/window/saving-and-undo.md#undo): a
   contact's change is undone by putting its vCard back (Update Contact's `previous`), a delete by
   making it again from the vCard it returned, and a group's change by Group Contacts' `previous`.
   */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message, type EngineMessage } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { deleteSyncedFirst } from '#lib/app/unsent.svelte.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';

export interface AddressBookInfo {
	id: string;
	key: string;
	name: string;
	colour?: string;
	icon?: string;
	kind: 'local' | 'account';
	/** Its kind's name, "Local" or "Account". */
	label: string;
	read_only: boolean;
	url?: string;
	/** An account's: the account's id and name, and deletions still to send. */
	account?: string;
	account_name?: string;
	unsent?: number;
	refresh?: number;
	error?: string;
	error_said?: EngineMessage | null;
	fetched?: number;
	contacts: number;
	groups: { name: string; contacts: number }[];
}

export interface Labelled {
	value: string;
	label: string;
}

export interface PostalAddress {
	street: string;
	city: string;
	region: string;
	postcode: string;
	country: string;
	label: string;
}

export interface ContactChange {
	at: number;
	by?: { kind: string; text?: string };
	text: string;
	/** `text` as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	said?: EngineMessage;
}

/** A contact as the engine gives it; `photo` only when one is asked for alone. */
export interface Contact {
	id: string;
	address_book: string;
	uid: string;
	name: string;
	given: string;
	family: string;
	emails: Labelled[];
	phones: Labelled[];
	addresses: PostalAddress[];
	organization: string;
	title: string;
	birthday: string;
	anniversary: string;
	websites: string[];
	notes: string;
	groups: string[];
	has_photo: boolean;
	not_synced: boolean;
	history: ContactChange[];
	photo?: string;
	created?: number;
	updated?: number;
}

/** What a contact's fields can be set to: a picture's path for the photo too. */
export type ContactFields = Partial<Pick<Contact, 'name' | 'given' | 'family' | 'emails' | 'phones' | 'addresses' | 'organization' | 'title' | 'birthday' | 'anniversary' | 'websites' | 'notes' | 'photo' | 'groups'>> & { address_book?: string };

/** What can be copied of a contact into a new one (Duplicate). */
export const FIELDS = ['name', 'given', 'family', 'emails', 'phones', 'addresses', 'organization', 'title', 'birthday', 'anniversary', 'websites', 'notes', 'photo', 'groups'] as const;

/** A contact dragged onto a group or an address book: the ids, one per line. */
export const CONTACT_DRAG_TYPE = 'application/x-jig-contacts';

export const books = $state<{ list: AddressBookInfo[]; loaded: boolean }>({ list: [], loaded: false });

export const findBook = (id: string | null | undefined) => books.list.find((b) => b.id === id);

/** An address book's colour as CSS. */
export const bookColour = (b: AddressBookInfo | undefined) => b?.colour ?? 'var(--colour-accent)';

/** The address books contacts can go in. */
export const writableBooks = () => books.list.filter((b) => !b.read_only);

/** A contact's photo, as the engine serves it; `v` makes a changed one load again. */
export const photoUrl = (c: Pick<Contact, 'id' | 'updated'>) => `/api/contact-photos/${encodeURIComponent(c.id)}?v=${c.updated ?? 0}`;

// ── Loading ──────────────────────────────────────────────────────────────────

let loading: Promise<void> | null = null;

export function loadBooks(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/address-books');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			books.list = (await res.json()).address_books;
		} catch (e) {
			report('error', rpt("Couldn't load the address books: {error}", { error: message(e) }));
		} finally {
			books.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** Contacts in these address books (in a group, when one is named), matching `search` closest
    first, or all by name when it's empty (the first `limit` from `offset`, when one is given);
    their photos left out. */
export async function findContacts(search: string, group: string, ids: string[], limit = 0, offset = 0): Promise<Contact[] | null> {
	const q = new URLSearchParams({ search, group, address_books: ids.join(','), limit: String(limit), offset: String(offset) });
	return (await engineCall<{ contacts: Contact[] }>('GET', `/api/contacts?${q}`, undefined, { quiet: true }))?.contacts ?? null;
}

/** A contact as the Contacts editor lists it before it's asked for: what its order and sections
    need (docs/editors/contacts.md#at-scale). */
export type Listed = Pick<Contact, 'id' | 'name' | 'organization' | 'address_book'>;

/** What `findContacts` gives with no limit, in its order, each only as `Listed`. */
export async function contactOrder(search: string, group: string, ids: string[]): Promise<Listed[] | null> {
	const q = new URLSearchParams({ search, group, address_books: ids.join(',') });
	const got = await engineCall<{ order: [string, string, string, string][] }>('GET', `/api/contact-order?${q}`, undefined, { quiet: true });
	return got?.order.map(([id, name, organization, address_book]) => ({ id, name: name ?? '', organization: organization ?? '', address_book })) ?? null;
}

/** These contacts, as `findContacts` gives them; those not found left out. */
export async function contactsById(ids: string[]): Promise<Contact[] | null> {
	if (!ids.length) return [];
	const q = new URLSearchParams(ids.map((id) => ['ids', id]));
	return (await engineCall<{ contacts: Contact[] }>('GET', `/api/contacts-by-id?${q}`, undefined, { quiet: true }))?.contacts ?? null;
}

/** A contact listed and not yet asked for, drawn with what's known of it. */
export const listedContact = (c: Listed): Contact => ({
	...c, uid: '', given: '', family: '', emails: [], phones: [], addresses: [], title: '', birthday: '', anniversary: '', websites: [], notes: '', groups: [],
	has_photo: false, not_synced: false, history: []
});

/** One contact with its photo. */
export const getContact = (id: string) => engineCall<Contact>('GET', contactUrl(id), undefined, { quiet: true });

/** A request to the engine, its error reported unless `quiet` (an undo step's, which rethrows). */
const call = <T>(method: string, path: string, body?: unknown, quiet = false) =>
	engineCall<T>(method, path, body, { quiet, rethrow: quiet, record: 'contacts' });

const bookUrl = (id: string) => `/api/address-books/${encodeURIComponent(id)}`;
const contactUrl = (id: string) => `/api/contacts/${id.split('/').map(encodeURIComponent).join('/')}`;

// ── Address books ────────────────────────────────────────────────────────────

export type BookFields = Partial<Pick<AddressBookInfo, 'name' | 'colour' | 'refresh'>> & { icon?: string | null };

/** A new address book of your own. Undoing deletes it. */
export async function createBook(doc: BookFields = {}): Promise<AddressBookInfo | null> {
	const made = await call<AddressBookInfo>('POST', '/api/address-books', { name: newName('Address Book'), ...doc });
	if (!made) return null;
	await loadBooks();
	const { id, name, colour, icon } = made;
	history.push({
		name: t('New Address Book'),
		undo: async () => {
			await call('DELETE', bookUrl(id), undefined, true);
			await loadBooks();
		},
		redo: async () => {
			await call('POST', '/api/address-books', { id, name, colour, icon }, true);
			await loadBooks();
		}
	});
	return made;
}

/** Change an address book's settings, as one undo step `name`. */
export async function updateBook(id: string, changes: BookFields, name: string): Promise<void> {
	const b = findBook(id);
	if (!b) return;
	const keys = Object.keys(changes) as (keyof BookFields)[];
	const old = Object.fromEntries(keys.map((k) => [k, $state.snapshot(b[k]) ?? null]));
	if (keys.every((k) => JSON.stringify(changes[k] ?? null) === JSON.stringify(old[k]))) return;
	if (!(await call('PATCH', bookUrl(id), changes))) return;
	await loadBooks();
	const apply = async (v: Record<string, unknown>) => {
		await call('PATCH', bookUrl(id), v, true);
		await loadBooks();
	};
	history.push({ name, undo: () => apply(old), redo: () => apply(changes) });
}

/** Delete an address book and its contacts; an account's is only left out of JIG. Undoing makes
    it again with its id: a local one's contacts from its vCard, read before it went (without
    their history), an account's from its server: its changes not yet sent go first, or it asks
    before they're lost. */
export async function deleteBook(id: string): Promise<void> {
	const b = findBook(id);
	if (!b || !(await history.mayDelete(b.name))) return;
	const vcf = b.kind !== 'local' || !b.contacts ? '' : await (await fetch(`${bookUrl(id)}/vcf`)).text().catch(() => '');
	const { name, colour, icon, kind, url, refresh, account } = $state.snapshot(b) as AddressBookInfo;
	if (!(await deleteSyncedFirst(bookUrl(id), name, 'contacts'))) return;
	await loadBooks();
	history.push({
		name: t('Delete Address Book'),
		deletes: true,
		undo: async () => {
			// The engine brings a local book's contacts back with it; only when it no longer has them
			// (it has restarted since) are they imported from the file read before, within the
			// limits an import has. Either way, a failure is said.
			const made = await call<AddressBookInfo>('POST', '/api/address-books', { id, name, colour, icon, kind, url, refresh, account });
			if (made && !made.contacts && vcf.includes('BEGIN:VCARD')) await call('POST', `${bookUrl(id)}/import`, { text: vcf });
			await loadBooks();
		},
		redo: async () => {
			await call('DELETE', bookUrl(id), undefined, true);
			await loadBooks();
		}
	});
}

/** Sync an account's address book both ways. Not an undo step: it changes nothing of the user's. */
export async function syncBook(id: string, quiet = false): Promise<void> {
	if (await call('POST', `${bookUrl(id)}/sync`, undefined, quiet)) await loadBooks();
}

type Imported = { added: number; changed: number; made: string[]; previous: { id: string; vcf: string }[] };

/** A `.vcf` file's contacts into an address book, by UID, as one undo step: undoing deletes those
    it made and puts back those it changed. */
export async function importContacts(id: string, path: string): Promise<Imported | null> {
	const got = await call<Imported>('POST', `${bookUrl(id)}/import`, { path });
	if (!got) return null;
	if (!got.added && !got.changed) {
		toast.info(rpt('No contacts were added or changed'));
		return got;
	}
	const added = rpt(['{n} contact added', '{n} contacts added'], { n: got.added });
	const updated = rpt(['{n} updated', '{n} updated'], { n: got.changed });
	toast.success(rpt('Imported: {added}, {updated}.', { added, updated }));
	await loadBooks();
	history.push({
		name: t('Import Contacts'),
		undo: async () => {
			for (const ref of got.made) await call('DELETE', contactUrl(ref), undefined, true);
			for (const p of got.previous) await call('PATCH', contactUrl(p.id), { vcf: p.vcf }, true);
			await loadBooks();
		},
		redo: async () => {
			await call('POST', `${bookUrl(id)}/import`, { path }, true);
			await loadBooks();
		}
	});
	return got;
}

/** Write an address book, or some contacts by their ids, to a `.vcf` file. Not an undo step: the
    file is the user's to keep. */
export async function exportContacts(path: string, book: string | null, ids: string[]): Promise<string | null> {
	const got = book
		? await engineCall<{ path: string }>('POST', `${bookUrl(book)}/export`, { path })
		: await engineCall<{ path: string }>('POST', '/api/contacts/export', { path, contacts: ids });
	return got?.path ?? null;
}

// ── Contacts ─────────────────────────────────────────────────────────────────

/** A new contact; undoing deletes it, and redoing puts it back from its vCard with its id. */
export async function createContact(doc: ContactFields, name = t('New Contact')): Promise<Contact | null> {
	const into = history.into;
	const made = await call<Contact>('POST', '/api/contacts', doc);
	if (!made) return null;
	let vcf = '';
	history.push({
		name,
		undo: async () => {
			vcf = (await call<{ vcf: string }>('DELETE', contactUrl(made.id), undefined, true))?.vcf ?? vcf;
		},
		redo: async () => void (await call('POST', '/api/contacts', { id: made.id, address_book: made.address_book, vcf }, true))
	}, into);
	return made;
}

/** A new contact in `into` or the first address book that takes changes: a Contact editor's New
    and File › Add › Contact. */
export const newContact = (into: string | undefined = writableBooks()[0]?.id): Promise<Contact | null> =>
	createContact({ name: newName('Contact'), ...(into ? { address_book: into } : {}) });

type Changed = Contact & { previous: { id: string; address_book: string; vcf: string } };

/** Change a contact's fields, or move it (`address_book`), as one undo step: undoing puts its
    vCard back as it was, where it was. */
export async function updateContact(id: string, changes: ContactFields, name: string): Promise<Contact | null> {
	const into = history.into;
	const done = await call<Changed>('PATCH', contactUrl(id), changes);
	if (!done) return null;
	const { previous } = done;
	history.push({
		name,
		undo: async () => void (await call('PATCH', contactUrl(id), { vcf: previous.vcf, address_book: previous.address_book }, true)),
		redo: async () => void (await call('PATCH', contactUrl(id), changes, true))
	}, into);
	return done;
}

/** Delete a contact; undoing makes it again from its vCard, with its id. */
async function deleteContact(id: string): Promise<void> {
	const into = history.into;
	const gone = await call<Contact & { vcf: string }>('DELETE', contactUrl(id));
	if (!gone) return;
	history.push({
		name: t('Delete Contact'),
		deletes: true,
		undo: async () => void (await call('POST', '/api/contacts', { id, address_book: gone.address_book, vcf: gone.vcf }, true)),
		redo: async () => void (await call('DELETE', contactUrl(id), undefined, true))
	}, into);
}

/** Delete contacts, as one undo step. */
export async function deleteContacts(ids: string[], name?: string): Promise<void> {
	if (!ids.length || !(await history.mayDelete(ids.length === 1 && name ? name : ids.length))) return;
	await history.together(ids.length > 1 ? t('Delete Contacts') : t('Delete Contact'), () => Promise.all(ids.map(deleteContact)));
}

/** Move contacts to an address book, as one undo step. */
export const moveContacts = (ids: string[], book: string) =>
	history.together(ids.length > 1 ? t('Move Contacts') : t('Move Contact'), () =>
		Promise.all(ids.map((id) => updateContact(id, { address_book: book }, t('Move Contact')))));

// ── Groups ───────────────────────────────────────────────────────────────────

type Grouped = { changed: number; previous: { id: string; groups: string[] }[] };

/** A change to groups through `path` with `body`, as one undo step: undoing puts each changed
    contact's groups back (Group Contacts' `previous`). */
async function regroup(path: string, body: Record<string, unknown>, name: string, deletes = false): Promise<boolean> {
	let got = await call<Grouped>('POST', path, body);
	if (!got) return false;
	await loadBooks();
	if (!got.changed) return true;
	history.push({
		name,
		deletes,
		undo: async () => {
			if (got?.previous.length) await call('POST', '/api/contact-groups', { previous: got.previous }, true);
			await loadBooks();
		},
		redo: async () => {
			got = await call<Grouped>('POST', path, body, true);
			await loadBooks();
		}
	});
	return true;
}

/** Add contacts to a group, take them out of one, or both (moving them from one to the other). */
export const groupContacts = (ids: string[], add: string, remove = '') =>
	regroup('/api/contact-groups', { contacts: ids, add, remove }, add ? t('Add to Group') : t('Remove from Group'));

/** Rename a group in the address books' contacts (all when none are named). */
export const renameGroup = (group: string, name: string, ids: string[]) =>
	regroup('/api/contact-groups/rename', { group, name, address_books: ids }, t('Rename Group'));

/** Take the address books' contacts out of a group, which goes with them. */
export const deleteGroup = async (group: string, ids: string[]) =>
	(await history.mayDelete(group)) && regroup('/api/contact-groups/delete', { group, address_books: ids }, t('Delete Group'), true);

// ── Following changes ────────────────────────────────────────────────────────

/** Calls `fn` when contacts may have changed, or anything after reconnecting. */
export function onContactsChange(fn: () => void): () => void {
	return onDataChange((c) => {
		if (['contacts', 'address_books', '*', 'reset'].includes(c.what)) fn();
	});
}

onDataChange((c) => {
	if (books.loaded && ['address_books', 'contacts', '*', 'reset'].includes(c.what)) void loadBooks();
});
