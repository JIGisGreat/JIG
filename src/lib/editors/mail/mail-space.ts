/* A Mail editor's area state (docs/editors/mail.md), and what other editors ask of one: Write
   Email's New Message and a message shown (a contact's), the workspace's Mail editor or one
   swapped in or popped up. `MailView` (`mail-view.svelte.ts`) acts on them. */

import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';

export interface MailSpace extends Record<string, unknown> {
	/** The folder shown, as `folderKey` makes it; empty for All Inboxes. */
	folder: string;
	query: string;
	/** The filter: From, To and Subject containing, and only unread, flagged or with attachments. */
	from: string;
	to: string;
	subject: string;
	unread: boolean;
	flagged: boolean;
	attachments: boolean;
	/** The message open, by id, and what else is selected. */
	selected: string | null;
	picked?: string[];
	/** The folders (T) and the sidebar (N). */
	folders: boolean;
	sidebar: boolean;
	/** The draft being written, by id; empty for a new message not yet saved. */
	writing?: string | null;
	/** New Message to these people (To's text), asked for from elsewhere, as a contact's Write
	    Email asks: started once and cleared. */
	write_to?: string | null;
	/** A message to show, asked for from elsewhere, as a contact's Activity asks: shown once and
	    cleared. */
	open_message?: Revealed | null;
}

/** An area's Mail editor state, made the first time. */
export const mailSpace = (area: AreaLeaf) =>
	area_space<MailSpace>(area, 'mail', () => ({
		folder: '', query: '', from: '', to: '', subject: '', unread: false, flagged: false, attachments: false,
		selected: null, folders: true, sidebar: true
	}));

/** A message shown from elsewhere: where it is, and its date, to list everything down to it. */
export interface Revealed {
	id: string;
	account: string;
	folder: string;
	date?: string | null;
}

/** Write Email (a contact's, docs/editors/contact.md#layout): New Message to `to` (To's text) in a
    Mail editor, the workspace's or one swapped in or popped up. */
export async function writeTo(to: string): Promise<void> {
	const area = await editorArea('mail');
	if (area) mailSpace(area).write_to = to;
}

/** A message shown in a Mail editor (a contact's Activity), the workspace's or one swapped in or
    popped up. */
export async function showMessage(m: Revealed): Promise<void> {
	const area = await editorArea('mail');
	if (area) mailSpace(area).open_message = { id: m.id, account: m.account, folder: m.folder, date: m.date };
}
