/* The Contact editor's area state and which contact it shows (docs/editors/contact.md), as the
   Event editor's (`calendar/event-space.ts`). */

import { layout, space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { areasOf, takeArea } from '#lib/app/open-editor.svelte.ts';

/** A Contact editor's area state. */
export interface ContactSpace extends Record<string, unknown> {
	/** Keep `contact` here rather than follow the active contact (Blender's pin). */
	pinned:  boolean;
	contact: string | null;
	sidebar: boolean;
	/** Its sections that are closed: `details`, `notes`, `activity`, `history`. */
	closed:  string[];
}

export const contactSpace = (area: AreaLeaf) => space<ContactSpace>(area, 'contact', () => ({ pinned: false, contact: null, sidebar: true, closed: [] }));

/** Opens or closes one of a Contact editor's sections. */
export function setContactSection(sp: ContactSpace, name: string, open: boolean): void {
	sp.closed = open ? sp.closed.filter((x) => x !== name) : [...sp.closed, name];
}

/** The id of the contact a Contact editor shows: its own when pinned, else the active one. */
export function contactShown(area: AreaLeaf): string | null {
	const sp = contactSpace(area);
	return sp.pinned ? sp.contact : layout.activeContact;
}

/** Show a contact in a Contact editor (double-clicking it, Open in Contact Editor): it becomes
    the active contact, which this workspace's Contact editors show unless they keep another;
    with none to show it, a pop-up opens, since the user was browsing their address book
    (docs/editors/contact.md#opening-it). */
export async function showContactPage(id: string): Promise<void> {
	layout.activeContact = id;
	if (areasOf('contact').some((a) => contactShown(a) === id)) return;
	await takeArea('contact', 'popup');
}
