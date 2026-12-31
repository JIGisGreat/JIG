/* What the Contacts editor lists, in order, and the contacts it shows, asked for by id
   (docs/editors/contacts.md#at-scale). */

import { engineCall } from '#lib/app/engine.svelte.ts';
import type { Contact } from './contacts.svelte.ts';
import { idChunks } from './id-chunks.ts';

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
	const answers = await Promise.all(
		idChunks(ids).map((some) => {
			const q = new URLSearchParams(some.map((id) => ['ids', id]));
			return engineCall<{ contacts: Contact[] }>('GET', `/api/contacts-by-id?${q}`, undefined, { quiet: true });
		})
	);
	if (answers.length && answers.every((a) => !a)) return null;
	return answers.flatMap((a) => a?.contacts ?? []);
}

/** A contact listed and not yet asked for, drawn with what's known of it. */
export const listedContact = (c: Listed): Contact => ({
	...c, uid: '', given: '', family: '', emails: [], phones: [], addresses: [], title: '', birthday: '', anniversary: '', websites: [], notes: '', groups: [],
	has_photo: false, not_synced: false, history: []
});
