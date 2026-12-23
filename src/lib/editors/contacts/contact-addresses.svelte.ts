/* Contacts by email address (docs/communication/contacts.md): the names Mail shows for senders
   and recipients, and the contact a sender, a recipient or an event's attendee opens
   (docs/editors/contact.md#opening-it). Loaded while something uses it, and again as contacts
   change. */

import { books, findContacts, loadBooks, onContactsChange } from './contacts.svelte.ts';

/** A contact as an address names it. */
export interface Known {
	id:   string;
	name: string;
}

class ContactAddresses {
	/** Each address, lowercase, and its contact. */
	map = $state.raw(new Map<string, Known>());
	#users = 0;
	#asked = 0;
	#off: (() => void) | null = null;

	async load(): Promise<void> {
		const n = ++this.#asked;
		await loadBooks();
		const got = books.list.length ? await findContacts('', '', books.list.map((b) => b.id)) : [];
		if (n !== this.#asked || got === null) return;
		const out = new Map<string, Known>();
		for (const c of got) for (const e of c.emails) if (e.value) out.set(e.value.trim().toLowerCase(), { id: c.id, name: c.name });
		this.map = out;
	}

	/** The contact with this address, if any. */
	of = (address: string | undefined): Known | undefined => (address ? this.map.get(address.trim().toLowerCase()) : undefined);

	/** Keep it loaded while the caller needs it; returns what lets go. */
	use(): () => void {
		if (this.#users++ === 0) {
			void this.load();
			this.#off = onContactsChange(() => void this.load());
		}
		return () => {
			if (--this.#users > 0) return;
			this.#off?.();
			this.#off = null;
		};
	}
}

export const contactAddresses = new ContactAddresses();
