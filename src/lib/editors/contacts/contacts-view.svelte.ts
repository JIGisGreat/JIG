/* One Contacts editor's state (docs/editors/contacts.md): the address book and group shown,
   search, the contacts the engine gave for them, the selection and the contact in the sidebar,
   and what acts on contacts. ContactsEditor.svelte makes one per area; its menus and keys are in
   `contacts-menus.ts`. The engine gives the order of what's shown, each contact only by its id,
   name, organization and address book, and the contacts themselves are asked for a page at a time
   as they come into view (docs/editors/contacts.md#at-scale). */

import { SvelteMap } from 'svelte/reactivity';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { viewFor } from '#lib/app/interface.svelte.ts';
import { layout, space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { shows } from '#lib/app/project.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { dragLabel } from '#lib/utils/drag_image.ts';
import { mapLimited } from '#lib/utils/map-limited.ts';
import {
	books, CONTACT_DRAG_TYPE, createContact, findBook, findContacts, getContact, groupContacts, onContactsChange,
	updateContact, writableBooks, FIELDS, type Contact, type ContactFields
} from './contacts.svelte.ts';
import { deleteContacts, moveContacts } from './contact-batches.ts';
import { contactOrder, contactsById, listedContact, type Listed } from './contact-listing.ts';
import { entriesOf, orderOf, rowStep, sectionsOf, type GroupBy } from './contact-sections.ts';

/** Contacts asked for at once, and how many past those in view are asked for too. */
const PAGE = 100;
const AHEAD = 30;
/** The most requests Duplicate makes at once. */
const AT_ONCE = 6;

export interface ContactsSpace extends Record<string, unknown> {
	/** The address book shown, by id; empty for All Contacts. */
	book: string;
	/** The group shown; empty for every contact. */
	group: string;
	query: string;
	/** The contact in the sidebar, by id, and what else is selected. */
	selected: string | null;
	picked?: string[];
	/** The address books (T) and the sidebar (N). */
	books: boolean;
	sidebar: boolean;
	all_projects?: boolean;
	/** Its sections that are closed, by their keys (`contact-sections.ts`). */
	closed?: string[];
}

/** An area's Contacts editor state, made the first time. */
export const contactsSpace = (area: AreaLeaf) =>
	area_space<ContactsSpace>(area, 'contacts', () => ({ book: '', group: '', query: '', selected: null, books: true, sidebar: true }));

/** Show a contact in a Contacts editor, selected, every address book and group shown. */
export async function showInContacts(id: string): Promise<void> {
	const area = await editorArea('contacts');
	if (!area) return;
	Object.assign(contactsSpace(area), { book: '', group: '', query: '', selected: id });
}

export class ContactsView {
	readonly #area: AreaLeaf;
	readonly #space: ContactsSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): ContactsSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = contactsSpace(area);
		this.pk = new Picking(this.#space, () => this.order);
	}

	readonly pk: Picking;

	/** The address books listed: in the window's project, its own, unless All Projects is on. */
	scoped = $derived(books.list.filter((b) => shows(b.key, this.space.all_projects)));
	/** The address books whose contacts are shown. */
	ids = $derived(this.space.book ? [this.space.book] : this.scoped.map((b) => b.id));
	book = $derived(findBook(this.space.book));
	/** The groups of the address books shown, by name, each with how many contacts it has. */
	groups = $derived.by(() => {
		const out = new Map<string, number>();
		for (const b of books.list) if (this.ids.includes(b.id)) for (const g of b.groups) out.set(g.name, (out.get(g.name) ?? 0) + g.contacts);
		return [...out].map(([name, contacts]) => ({ name, contacts })).sort((a, b) => a.name.localeCompare(b.name));
	});

	/** What's shown, in order: the engine's for the address books, group and search shown. */
	rows = $state.raw<Listed[]>([]);
	loaded = $state(false);
	#asked = 0;
	/** The contacts asked for so far, by id, and those being asked for. */
	readonly #got = new SvelteMap<string, Contact>();
	readonly #asking = new Set<string>();
	/** The entries in view, from the list (`view`). */
	#first = 0;
	#end = 0;

	/** List or Cards, and how they're grouped (the area's view options, docs/editors/contacts.md#grouped-and-as-cards):
	    never while searching, which lists the closest first, nor by address book while one is
	    shown. */
	/** Whether a card has a background of its own, or is transparent (the Card Backgrounds view option). */
	card_backgrounds = $derived(viewFor(this.area, 'contacts').backgrounds !== false);
	display = $derived(viewFor(this.area, 'contacts').display === 'cards' ? 'cards' : 'list');
	group_by = $derived.by((): GroupBy => {
		const by = viewFor(this.area, 'contacts').group as GroupBy;
		return this.space.query.trim() || (by === 'book' && this.space.book) ? 'none' : by;
	});
	sections = $derived(sectionsOf(this.rows, this.group_by, this.scoped, { no_organization: t('No Organization') }));
	/** How many cards fit across, measured by the grid. */
	columns = $state(1);
	/** What the list or the grid draws: headings, and contacts or rows of cards. */
	entries = $derived(entriesOf(this.sections, this.space.closed ?? [], this.display === 'cards' ? this.columns : 0));
	order = $derived(orderOf(this.sections, this.space.closed ?? []));
	by_id = $derived(new Map(this.rows.map((c) => [c.id, c])));
	chosen = $derived.by(() => this.pk.chosen.flatMap((id) => { const c = this.by_id.get(id); return c ? [this.shown(c)] : []; }));

	/** A contact listed, as it's drawn: itself once it's been asked for, else what's listed of it. */
	shown = (c: Listed): Contact => this.#got.get(c.id) ?? listedContact(c);

	/** The contact in the sidebar, with its photo, asked for when it's selected. */
	detail = $state.raw<Contact | null>(null);
	/** The address book or group whose name is being typed (`book:<id>`, `group:<name>`), and
	    the group a new one's name is typed for (the contacts it's for). */
	renaming = $state<string | null>(null);
	naming = $state<string[] | null>(null);
	/** The address book whose Icon dialog is open. */
	icon_for = $state<string | null>(null);

	/** Ask the engine for the contacts shown: their order, and those in view again. `fresh` when
	    what's shown changed (the editor's call): then, unless searching (which costs the page as
	    much as the order), the first page is asked for first and shown as soon as it comes, if
	    the order is still to come and the page starts it (no sections, or by first letter). */
	async load(fresh = false): Promise<void> {
		const n = ++this.#asked;
		const query = this.space.query.trim();
		if (!this.ids.length) {
			this.rows = [];
			this.loaded = true;
			return;
		}
		if (fresh) this.#got.clear();
		const page = fresh && !query ? findContacts('', this.space.group, this.ids, PAGE) : null;
		const order = contactOrder(query, this.space.group, this.ids);
		if (page) {
			let ordered = false;
			void order.then(() => (ordered = true));
			const got = await page;
			if (n !== this.#asked) return;
			for (const c of got ?? []) this.#got.set(c.id, c);
			if (got && !ordered && (this.group_by === 'none' || this.group_by === 'letter')) {
				this.rows = got;
				this.loaded = true;
			}
		}
		const got = await order;
		if (n !== this.#asked || !got) return;
		this.rows = got;
		this.loaded = true;
		if (!fresh) this.#again();
		this.#fill();
	}

	/** The entries in view, as the list scrolls: their contacts are asked for. */
	view(first: number, end: number): void {
		this.#first = first;
		this.#end = end;
		this.#fill();
	}

	/** The ids of the contacts in view, then a few past it and before it: counted in contacts,
	    so a Cards row's many don't multiply them. */
	#inView(): string[] {
		const ids = (from: number, to: number) => this.entries.slice(from, to).flatMap((e) => (e.row ? [e.row.id] : (e.cards ?? []).map((c) => c.id)));
		const first = Math.max(0, this.#first);
		const before = ids(Math.max(0, first - AHEAD), first).slice(-AHEAD);
		return [...ids(first, this.#end), ...ids(this.#end, this.#end + AHEAD).slice(0, AHEAD), ...before];
	}

	/** Ask for the contacts in view not yet asked for, a page at a time. */
	#fill(): void {
		this.#askFor(this.#inView().filter((id) => !this.#got.has(id) && !this.#asking.has(id)));
	}

	#askFor(ids: string[]): void {
		for (let i = 0; i < ids.length; i += PAGE) void this.#ask(ids.slice(i, i + PAGE));
	}

	async #ask(ids: string[]): Promise<void> {
		const n = this.#asked;
		for (const id of ids) this.#asking.add(id);
		try {
			const got = await contactsById(ids);
			if (n === this.#asked) for (const c of got ?? []) this.#got.set(c.id, c);
		} finally {
			for (const id of ids) this.#asking.delete(id);
			// An answer for what was shown before is thrown away, and what's shown now skipped
			// these while they were being asked for: ask for them again.
			if (n !== this.#asked) this.#fill();
		}
	}

	/** After a change: those in view asked for again, the rest forgotten until they're shown. */
	#again(): void {
		const ids = this.#inView();
		const keep = new Set(ids);
		for (const id of [...this.#got.keys()]) if (!keep.has(id)) this.#got.delete(id);
		this.#askFor(ids);
	}

	/** The selected contact, with its photo, for the sidebar. */
	async loadDetail(): Promise<void> {
		const id = this.space.selected;
		const got = id ? await getContact(id) : null;
		if (this.space.selected === id) this.detail = got;
	}

	/** Follow changes to contacts, a moment after the last. */
	follow(): () => void {
		let pending: ReturnType<typeof setTimeout> | undefined;
		const off = onContactsChange(() => {
			clearTimeout(pending);
			pending = setTimeout(() => {
				void this.load();
				void this.loadDetail();
			}, 150);
		});
		return () => {
			clearTimeout(pending);
			off();
		};
	}

	/** Show an address book (empty for All Contacts) or a group of the address books shown. */
	show(book: string, group = ''): void {
		this.space.book = book;
		this.space.group = group;
	}

	/** A contact clicked, in the list or a card: selected as every list's are, and active again
	    when it's the one shown, for Contact editors that showed another since. */
	click(e: MouseEvent, id: string): void {
		this.pk.click(e, id);
		if (this.space.selected === id) layout.activeContact = id;
	}

	/** A contact dragged, with the others selected when it's among them. */
	drag(e: DragEvent, c: Contact): void {
		const ids = this.pk.marked.has(c.id) ? this.pk.chosen : [c.id];
		e.dataTransfer?.setData(CONTACT_DRAG_TYPE, ids.join('\n'));
		if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copyMove';
		dragLabel(e, ids.length > 1 ? t(['{n} contact', '{n} contacts'], { n: ids.length }) : c.name);
	}

	/** Open or close a section. */
	fold(key: string): void {
		const closed = this.space.closed ?? [];
		this.space.closed = closed.includes(key) ? closed.filter((k) => k !== key) : [...closed, key];
	}

	/** Up and Down among the cards: the one a row above or below. */
	stepRow(by: number): void {
		const next = rowStep(this.entries, this.space.selected ?? '', by);
		if (next) this.pk.choose([next], next);
	}

	/** J and K, Up and Down in the list: the contact before or after the one shown. */
	step(by: number): void {
		if (!this.order.length) return;
		const at = this.space.selected ? this.order.indexOf(this.space.selected) : -1;
		const next = this.order[Math.max(0, Math.min(this.order.length - 1, at < 0 ? 0 : at + by))];
		this.pk.choose([next], next);
	}

	// ── Making and changing ─────────────────────────────────────────────────

	/** Where a new contact goes: the address book shown, else the first that can change. */
	home = $derived(this.book && !this.book.read_only ? this.book.id : writableBooks().find((b) => this.ids.includes(b.id))?.id);

	/** A new contact, in the group shown, selected with its name to type in the sidebar. */
	async make(fields: ContactFields = {}, name?: string): Promise<Contact | null> {
		const group = this.space.group;
		const made = await createContact({ ...(this.home ? { address_book: this.home } : {}), ...(group ? { groups: [group] } : {}), ...fields }, name);
		if (!made) return null;
		this.space.query = '';
		await this.load();
		this.pk.choose([made.id], made.id);
		this.space.sidebar = true;
		return made;
	}

	/** Copies of what's selected, each beside it in its address book. */
	async duplicate(list: Contact[] = this.chosen): Promise<void> {
		const full = await mapLimited(list, AT_ONCE, async (c) => (await getContact(c.id)) ?? c);
		const made: Contact[] = [];
		const copy = (c: Contact) => {
			const fields = Object.fromEntries(FIELDS.map((k) => [k, c[k]])) as ContactFields;
			const book = findBook(c.address_book)?.read_only ? this.home : c.address_book;
			return createContact({ ...fields, address_book: book }, t('Duplicate Contact')).then((m) => m && made.push(m));
		};
		// A few at a time: a browser refuses thousands of requests made at once.
		await history.together(t('Duplicate Contacts'), () => {
			const into = history.into;
			return mapLimited(full, AT_ONCE, (c) => history.within(into, () => copy(c)));
		});
		if (!made.length) return;
		await this.load();
		this.pk.choose(made.map((m) => m.id), made[0].id);
	}

	/** Change the contact in the sidebar, as one undo step `name`. */
	async change(c: Contact, fields: ContactFields, name: string): Promise<void> {
		const done = await updateContact(c.id, fields, name);
		if (!done) return;
		if (this.space.selected === c.id) this.detail = done;
		await this.load();
	}

	async remove(list: Contact[] = this.chosen): Promise<void> {
		const gone = list.filter((c) => !findBook(c.address_book)?.read_only);
		if (!gone.length) return;
		await deleteContacts(gone.map((c) => c.id), gone[0].name);
		await this.load();
	}

	/** Contacts dropped on an address book: moved there. */
	async moveTo(ids: string[], book: string): Promise<void> {
		const moving = ids.filter((id) => this.by_id.get(id)?.address_book !== book);
		if (!moving.length || findBook(book)?.read_only) return;
		await moveContacts(moving, book);
		await this.load();
	}

	/** Contacts dropped on a group, or Add to Group: added to it. */
	async addTo(ids: string[], group: string): Promise<void> {
		if (!ids.length || !group.trim()) return;
		if (await groupContacts(ids, group.trim())) await this.load();
	}

	/** Remove from Group: what's selected taken out of the group shown. */
	async takeOut(ids: string[], group = this.space.group): Promise<void> {
		if (!ids.length || !group) return;
		if (await groupContacts(ids, '', group)) await this.load();
	}
}
