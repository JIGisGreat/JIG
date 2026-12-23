/* Accounts' mail (docs/communication/mail/README.md), as the engine has it: the folders shared by
   every Mail editor and followed through `changed` announcements, and requests for messages, which
   an editor asks for a page at a time as its list scrolls (a folder can hold 50,000). Changes made
   here are undo steps (docs/editors/window/saving-and-undo.md#undo): flags and moves are undone
   with Update Messages' `previous`, which puts each message's folder and flags back, a delete to
   the Trash among them; a folder made is deleted, a folder renamed is named back. Deleting for good
   and deleting a folder can't be undone, so the editor asks first. */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message as error_text, type EngineMessage } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';

/** A folder as List Mail Folders gives it: `id` is its path as the server has it, `path` as read. */
export interface MailFolder {
	id: string;
	account: string;
	name: string;
	path: string;
	role: string | null;
	synced: boolean;
	selectable: boolean;
	messages: number;
	unread: number;
	delimiter: string;
	fetched: number | null;
	error: string | null;
	error_said?: EngineMessage | null;
}

export interface Address {
	name: string;
	address: string;
}

export interface Attachment {
	name: string;
	type: string;
	size: number;
	cid?: string;
}

/** A message as Find Messages gives it, without its body. */
export interface MailMessage {
	id: string;
	account: string;
	folder: string;
	message_id: string;
	thread: string;
	from: Address;
	to: Address[];
	cc: Address[];
	reply_to: Address[];
	subject: string;
	date: string | null;
	arrived: string | null;
	size: number;
	read: boolean;
	flagged: boolean;
	answered: boolean;
	draft: boolean;
	keywords: string[];
	attachments: Attachment[];
	/** False while a change made in JIG waits to be sent (Not Synced). */
	synced: boolean;
}

/** A message as Get Message gives it: its text, whether it has HTML and pictures from the web
    in it, and every header as it came. */
export interface FullMessage extends MailMessage {
	text: string;
	has_html: boolean;
	web_pictures: boolean;
	headers: { name: string; value: string }[];
	/** Whom it's copied to unseen: only a draft or a copy in Sent says. */
	bcc?: Address[];
}

/** What a list asks for: Find Messages' filters. */
export interface MailQuery {
	accounts: string[];
	folder: string;
	from?: string;
	to?: string;
	subject?: string;
	text?: string;
	unread?: boolean;
	flagged?: boolean;
	attachments?: boolean;
	thread?: string;
	/** From, to or copied to one of these addresses, whole (commas between). */
	address?: string;
	/** Dated then or later (ISO). */
	since?: string;
}

/** Messages dragged onto a folder: their ids, one per line. */
export const MAIL_DRAG_TYPE = 'application/x-jig-mail';

/** The roles, in the order the folders list them after the Inbox. */
export const ROLES = ['inbox', 'drafts', 'sent', 'archive', 'junk', 'trash'] as const;

export const folders = $state<{ list: MailFolder[]; loaded: boolean }>({ list: [], loaded: false });

/** A folder's key in an area's state: its account and path. */
export const folderKey = (f: Pick<MailFolder, 'account' | 'id'>) => `${f.account}/${f.id}`;

export function findFolder(key: string | null | undefined): MailFolder | undefined {
	if (!key) return undefined;
	const at = key.indexOf('/');
	return folders.list.find((f) => f.account === key.slice(0, at) && f.id === key.slice(at + 1));
}

/** An account's folder by its path or role. */
export const folderOf = (account: string, ref: string) => folders.list.find((f) => f.account === account && (f.id === ref || f.role === ref));

/** A message's HTML as the engine serves it for the frame (`api/mail.py`). */
export const pageUrl = (id: string, pictures: boolean) => `/api/mail/${encodeURIComponent(id)}/page${pictures ? '?pictures=true' : ''}`;

// ── Loading ──────────────────────────────────────────────────────────────────

let loading: Promise<void> | null = null;

export function loadFolders(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/mail-folders');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			folders.list = (await res.json()).folders;
		} catch (e) {
			report('error', rpt("Couldn't load the mail folders: {error}", { error: error_text(e) }));
		} finally {
			folders.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** Messages that match, newest first, `limit` of them (0 for all), dated before `before` when
    it's given (the next page of a list, as an ISO date and time). */
export async function findMessages(q: MailQuery, limit: number, before = ''): Promise<MailMessage[] | null> {
	const params = new URLSearchParams({ accounts: q.accounts.join(','), folder: q.folder, limit: String(limit) });
	if (before) params.set('before', before);
	for (const k of ['from', 'to', 'subject', 'text', 'thread', 'address', 'since'] as const) if (q[k]?.trim()) params.set(k, q[k].trim());
	for (const k of ['unread', 'flagged', 'attachments'] as const) if (q[k]) params.set(k, 'true');
	return (await engineCall<{ messages: MailMessage[] }>('GET', `/api/mail?${params}`, undefined, { quiet: true }))?.messages ?? null;
}

/** One message with its text, fetched from its server the first time. */
export const getMessage = (id: string) => engineCall<FullMessage>('GET', `/api/mail/${encodeURIComponent(id)}`);

/** A request to the engine, its error reported unless `quiet` (an undo step's, which rethrows). */
const call = <T>(method: string, path: string, body?: unknown, quiet = false) => engineCall<T>(method, path, body, { quiet, rethrow: quiet, record: 'mail' });

/** Sync an account's mail, or one folder of it, now. Not an undo step: it changes nothing. */
export async function syncMail(account = '', folder = '', quiet = false): Promise<void> {
	if (await call('POST', '/api/mail-folders/sync', { account, folder }, quiet)) await loadFolders();
}

// ── Messages ─────────────────────────────────────────────────────────────────

type Previous = { id: string; folder: string; read: boolean; flagged: boolean }[];
export type MessageChange = { read?: boolean; flagged?: boolean; folder?: string };

/** Mark messages read or flagged, or move them to a folder (by path or role), as one undo step
    `name`: undoing puts their folders and flags back. */
export async function updateMessages(ids: string[], change: MessageChange, name: string): Promise<boolean> {
	if (!ids.length) return false;
	const got = await call<{ changed: number; previous: Previous }>('POST', '/api/mail/update', { messages: ids, ...change });
	if (!got) return false;
	if (got.changed)
		history.push({
			name,
			undo: async () => void (await call('POST', '/api/mail/update', { previous: got.previous }, true)),
			redo: async () => void (await call('POST', '/api/mail/update', { messages: ids, ...change }, true))
		});
	return true;
}

/** A message shown marked read, as Thunderbird does. Not an undo step: M marks it unread again,
    and a step for every message read would bury the user's own. */
export const markSeen = async (id: string) => !!(await call('POST', '/api/mail/update', { messages: [id], read: true }, false));

/** Messages to the Trash, or deleted for good from it (which the editor asks about first). What
    went to the Trash is one undo step; what was deleted for good is gone. */
export async function deleteMessages(ids: string[]): Promise<boolean> {
	if (!ids.length) return false;
	const got = await call<{ moved: number; deleted: number; previous: Previous }>('POST', '/api/mail/delete', { messages: ids });
	if (!got) return false;
	if (got.moved) {
		const moved = got.previous.map((p) => p.id);
		history.push({
			name: moved.length > 1 ? t('Delete Messages') : t('Delete Message'),
			deletes: true,
			undo: async () => void (await call('POST', '/api/mail/update', { previous: got.previous }, true)),
			redo: async () => void (await call('POST', '/api/mail/delete', { messages: moved }, true))
		});
	}
	return true;
}

/** Write a message's attachments, or those named, into a folder. Not an undo step: the files are
    the user's to keep. */
export async function saveAttachments(id: string, folder: string, names: string[] = []): Promise<string[] | null> {
	const got = await engineCall<{ paths: string[] }>('POST', `/api/mail/${encodeURIComponent(id)}/attachments`, { folder, names, if_exists: 'increment' });
	if (got) report('info', rpt(['Saved {n} attachment', 'Saved {n} attachments'], { n: got.paths.length }));
	return got?.paths ?? null;
}

// ── Folders ──────────────────────────────────────────────────────────────────

/** A new folder in an account, inside `parent` or at the top; undoing deletes it. */
export async function createFolder(account: string, name: string, parent = ''): Promise<MailFolder | null> {
	const made = await call<MailFolder>('POST', '/api/mail-folders', { account, name, parent });
	if (!made) return null;
	await loadFolders();
	let path = made.id;
	history.push({
		name: t('New Folder'),
		undo: async () => {
			await call('POST', '/api/mail-folders/delete', { account, folder: path }, true);
			await loadFolders();
		},
		redo: async () => {
			path = (await call<MailFolder>('POST', '/api/mail-folders', { account, name, parent }, true))?.id ?? path;
			await loadFolders();
		}
	});
	return made;
}

/** Rename a folder where it is; undoing names it back. */
export async function renameFolder(f: MailFolder, name: string): Promise<MailFolder | null> {
	if (!name.trim() || name === f.name) return null;
	const old = f.name;
	const done = await call<MailFolder>('POST', '/api/mail-folders/rename', { account: f.account, folder: f.id, name });
	if (!done) return null;
	await loadFolders();
	let now = done.id;
	let before = f.id;
	history.push({
		name: t('Rename Folder'),
		undo: async () => {
			before = (await call<MailFolder>('POST', '/api/mail-folders/rename', { account: f.account, folder: now, name: old }, true))?.id ?? before;
			await loadFolders();
		},
		redo: async () => {
			now = (await call<MailFolder>('POST', '/api/mail-folders/rename', { account: f.account, folder: before, name }, true))?.id ?? now;
			await loadFolders();
		}
	});
	return done;
}

/** Delete a folder and the messages in it, on its server; the editor asks first. */
export async function deleteFolder(f: MailFolder): Promise<boolean> {
	const done = await call('POST', '/api/mail-folders/delete', { account: f.account, folder: f.id });
	await loadFolders();
	return !!done;
}

// ── Following changes ────────────────────────────────────────────────────────

/** Calls `fn` when messages may have changed, or anything after reconnecting. */
export function onMailChange(fn: () => void): () => void {
	return onDataChange((c) => {
		if (['mail', 'mail_folders', '*', 'reset'].includes(c.what)) fn();
	});
}

// The folders' counts change with their messages: listed again a moment after the last change.
let pending: ReturnType<typeof setTimeout> | undefined;
onDataChange((c) => {
	if (!folders.loaded || !['mail', 'mail_folders', 'accounts', '*', 'reset'].includes(c.what)) return;
	clearTimeout(pending);
	pending = setTimeout(() => void loadFolders(), 200);
});
