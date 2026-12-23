/* The Contacts editor's list grouped, and its cards in rows (docs/editors/contacts.md#grouped-and-as-cards):
   the contacts the engine gave, already by name, put in sections by their name's first letter,
   their organization or the address book each is from, and each section's cards cut into rows of
   as many as fit across, so a long list is drawn a row at a time (`VirtualList`). No runes, so
   it's tested beside it (`contact-sections.test.ts`). */

export type GroupBy = 'none' | 'letter' | 'organization' | 'book';

/** What grouping needs of a contact. */
export interface Grouped {
	id: string;
	name: string;
	organization: string;
	address_book: string;
}

export interface Section<T> {
	/** `letter:A`, `organization:acme`, `book:<id>`, or `all` while ungrouped: what's kept closed. */
	key: string;
	/** Empty while ungrouped, when the section has no heading. */
	label: string;
	items: T[];
}

/** The word for what has no organization, in the language shown. */
export interface SectionWords {
	no_organization: string;
}

/** A name's first letter, its accent taken off and in capitals; `#` for a digit, a sign or none. */
export function firstLetter(name: string): string {
	const c = [...name.trim().normalize('NFD').replace(/\p{M}/gu, '')][0] ?? '';
	return /\p{L}/u.test(c) ? c.toLocaleUpperCase() : '#';
}

const compare = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: 'base', numeric: true });

/** The contacts in sections, in the order the contacts came within each. `books` is the address
    books shown, in order, by which `book` sections are ordered and named. */
export function sectionsOf<T extends Grouped>(rows: T[], by: GroupBy, books: { id: string; name: string }[], words: SectionWords): Section<T>[] {
	if (by === 'none') return rows.length ? [{ key: 'all', label: '', items: rows }] : [];
	const out = new Map<string, Section<T>>();
	for (const c of rows) {
		let key: string;
		let label: string;
		if (by === 'letter') {
			label = firstLetter(c.name);
			key = `letter:${label}`;
		} else if (by === 'organization') {
			label = c.organization.trim();
			key = `organization:${label.toLocaleLowerCase()}`;
		} else {
			label = c.address_book;
			key = `book:${label}`;
		}
		let s = out.get(key);
		if (!s) out.set(key, (s = { key, label, items: [] }));
		s.items.push(c);
	}
	const list = [...out.values()];
	if (by === 'book') {
		const at = new Map(books.map((b, i) => [b.id, i]));
		for (const s of list) s.label = books[at.get(s.label) ?? -1]?.name ?? s.label;
		const place = (s: Section<T>) => at.get(s.key.slice(5)) ?? books.length;
		return list.sort((a, b) => place(a) - place(b) || compare(a.label, b.label));
	}
	// What has no letter (#) or organization goes last.
	const last = by === 'letter' ? 'letter:#' : 'organization:';
	for (const s of list) if (s.key === 'organization:') s.label = words.no_organization;
	return list.sort((a, b) => Number(a.key === last) - Number(b.key === last) || compare(a.label, b.label));
}

/** One thing the list or the grid draws: a section's heading, a contact (the list), or a row of
    contacts (the grid). */
export interface Entry<T> {
	key: string;
	section?: Section<T>;
	row?: T;
	cards?: T[];
}

/** The sections as one list to draw: each heading (none while ungrouped), then its contacts one
    to a row, or `columns` to a row for the grid; a closed section's left out. */
export function entriesOf<T extends Grouped>(sections: Section<T>[], closed: readonly string[], columns = 0): Entry<T>[] {
	const out: Entry<T>[] = [];
	for (const s of sections) {
		if (s.label) out.push({ key: `section:${s.key}`, section: s });
		if (s.label && closed.includes(s.key)) continue;
		if (columns < 1) for (const c of s.items) out.push({ key: c.id, row: c });
		else for (let i = 0; i < s.items.length; i += columns) out.push({ key: `${s.key}#${i}`, cards: s.items.slice(i, i + columns) });
	}
	return out;
}

/** The contacts in the order they're drawn, a closed section's left out: what Up, Down and a
    Shift+click's range go through. */
export const orderOf = <T extends Grouped>(sections: Section<T>[], closed: readonly string[]): string[] =>
	sections.flatMap((s) => (s.label && closed.includes(s.key) ? [] : s.items.map((c) => c.id)));

/** In the grid, the contact `dy` rows down (up while negative) from `id`, in the same column or
    the last of a shorter row; `id` itself at the top or bottom. */
export function rowStep<T extends Grouped>(entries: Entry<T>[], id: string, dy: number): string | undefined {
	const rows = entries.filter((e) => e.cards);
	const at = rows.findIndex((e) => e.cards?.some((c) => c.id === id));
	if (at < 0) return rows[0]?.cards?.[0]?.id;
	const column = rows[at].cards?.findIndex((c) => c.id === id) ?? 0;
	const to = rows[Math.max(0, Math.min(rows.length - 1, at + dy))].cards ?? [];
	return to[Math.min(column, to.length - 1)]?.id;
}
