/* One Mail editor's state (docs/editors/mail.md): the folder shown, search and the filter, the
   messages the engine gave for them a page at a time, the selection and the message open, and
   what acts on messages. MailEditor.svelte makes one per area; its menus and keys are in
   `mail-menus.ts`, and its area state, and showing a message from elsewhere, in `mail-space.ts`. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { contactAddresses } from '#lib/editors/contacts/contact-addresses.svelte.ts';
import {
	deleteMessages, findFolder, findMessages, folderOf, folders, getMessage, markSeen, onMailChange, updateMessages,
	type FullMessage, type MailFolder, type MailMessage, type MailQuery, type MessageChange
} from './mail.svelte.ts';
import { mailSpace, type MailSpace, type Revealed } from './mail-space.ts';
import { startDraft, Writing } from './writing.svelte.ts';

/** How many messages the list asks for at a time. */
export const PAGE = 200;

export class MailView {
	readonly #area: AreaLeaf;
	readonly #space: MailSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): MailSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = mailSpace(area);
		this.pk = new Picking(this.#space, () => this.order);
		const w = this.#space.writing;
		if (w) void this.editDraft(w);
		else if (w === '') this.compose();
	}

	readonly pk: Picking;

	/** The folder shown; undefined for All Inboxes. */
	folder = $derived(findFolder(this.space.folder));
	/** What the list asks Find Messages for. */
	query = $derived.by((): MailQuery => {
		const s = this.space;
		const f = this.folder;
		return {
			accounts: f ? [f.account] : [...new Set(folders.list.filter((x) => x.role === 'inbox').map((x) => x.account))],
			folder: f ? f.id : 'inbox',
			from: s.from, to: s.to, subject: s.subject, text: s.query, unread: s.unread, flagged: s.flagged, attachments: s.attachments
		};
	});
	/** The query as a string: the list is asked for again when it changes. */
	key = $derived(JSON.stringify(this.query));
	/** Drafts and Sent show whom they went to rather than whom they came from. */
	outgoing = $derived(this.folder?.role === 'drafts' || this.folder?.role === 'sent');

	rows = $state.raw<MailMessage[]>([]);
	loaded = $state(false);
	/** There may be more past the last row: the list asks for them as it scrolls near the end. */
	more = $state(false);
	#asked = 0;
	/** A message shown from elsewhere, until the list that has it is loaded. */
	#reaching: Revealed | null = null;
	#paging = false;

	order = $derived(this.rows.map((m) => m.id));
	by_id = $derived(new Map(this.rows.map((m) => [m.id, m])));
	chosen = $derived.by(() => this.pk.chosen.flatMap((id) => this.by_id.get(id) ?? []));

	/** The message open, with its text, asked for when it's selected. */
	detail = $state.raw<FullMessage | null>(null);
	/** Messages whose pictures from the web are shown, since Show Pictures was clicked. */
	pictures = $state<string[]>([]);
	/** What asks before it's done (deleting for good, a folder deleted, the Trash emptied). */
	asking = $state<{ title: string; description: string; label: string; go: () => Promise<unknown> } | null>(null);
	/** The folder whose name is being typed (its key), and the account or folder a new one's
	    name is typed in (`account:<id>` or a folder's key). */
	renaming = $state<string | null>(null);
	naming = $state<string | null>(null);

	/** Contacts by email address, for the names shown and the sidebar's Open. */
	get contacts() {
		return contactAddresses.map;
	}

	/** Ask the engine for the messages shown: as many as are loaded, at least a page. */
	async load(): Promise<void> {
		const n = ++this.#asked;
		const q = this.query;
		const want = Math.max(PAGE, this.rows.length);
		let got = q.accounts.length ? await findMessages(q, want) : [];
		// A message shown from elsewhere, older than the first page: everything down to it, once
		// its folder is the one listed (the folders may still be loading).
		const reach = this.#reaching;
		const there = !!reach && this.folder?.account === reach.account && this.folder.id === reach.folder;
		if (got && there && reach.date && got.length >= want && !got.some((m) => m.id === reach.id)) {
			got = (await findMessages({ ...q, since: reach.date }, 0)) ?? got;
		}
		if (n !== this.#asked || !got) return;
		if (there && this.#reaching === reach) this.#reaching = null;
		this.rows = got;
		this.more = got.length >= want;
		this.loaded = true;
	}

	/** The next page, as the list scrolls near its end. */
	async loadMore(): Promise<void> {
		if (!this.more || this.#paging) return;
		const n = this.#asked;
		// Before the last row's date and a second after it, so messages of the same second on
		// both pages aren't missed; those already listed are left out.
		const last = this.rows.at(-1)?.date;
		if (!last) return void (this.more = false);
		this.#paging = true;
		try {
			const got = await findMessages(this.query, PAGE, new Date(Date.parse(last) + 1000).toISOString());
			if (n !== this.#asked || !got) return;
			const have = new Set(this.order);
			const fresh = got.filter((m) => !have.has(m.id));
			this.rows = [...this.rows, ...fresh];
			this.more = got.length >= PAGE && fresh.length > 0;
		} finally {
			this.#paging = false;
		}
	}

	/** Start again from the top: another folder, search or filter. */
	reset(): void {
		this.rows = [];
		this.loaded = false;
		void this.load();
	}

	/** The message selected, with its text, for the body and the sidebar. */
	async loadDetail(): Promise<void> {
		const id = this.space.selected;
		const got = id ? await getMessage(id) : null;
		if (this.space.selected === id) this.detail = got;
	}

	/** Shown a moment, an unread message is marked read, as Thunderbird does; not an undo step,
	    since M marks it unread again. */
	markShown(id: string): void {
		const m = this.by_id.get(id);
		if (m && !m.read) void markSeen(id).then((ok) => void (ok && this.load()));
	}

	loadContacts = (): Promise<void> => contactAddresses.load();

	/** A sender's or recipient's name: their contact's, else what the message gives. */
	nameOf = (a: { name: string; address: string } | undefined): string => (a ? this.contacts.get(a.address.toLowerCase())?.name || a.name || a.address : '');

	/** Follow changes to messages and contacts, a moment after the last. */
	follow(): () => void {
		let pending: ReturnType<typeof setTimeout> | undefined;
		const offMail = onMailChange(() => {
			clearTimeout(pending);
			pending = setTimeout(() => {
				void this.load();
				void this.loadDetail();
			}, 150);
		});
		const offContacts = contactAddresses.use();
		return () => {
			clearTimeout(pending);
			offMail();
			offContacts();
		};
	}

	/** A message shown from elsewhere (`showMessage`): its folder, unsearched and unfiltered, with
	    it selected, after what was being written is saved; listed down to it when it's older
	    than the first page. */
	async reveal(m: Revealed): Promise<void> {
		await this.closeWriting();
		this.#reaching = m;
		const key = `${m.account}/${m.folder}`;
		const before = this.key;
		Object.assign(this.space, { query: '', from: '', to: '', subject: '', unread: false, flagged: false, attachments: false });
		this.show(key);
		this.pk.choose([m.id], m.id);
		// The folder already shown, unfiltered, isn't asked for again by itself.
		if (this.key === before && !this.by_id.has(m.id)) void this.load();
	}

	/** Show a folder (by its key; empty for All Inboxes). */
	show(key: string): void {
		if (this.space.folder === key) return;
		this.space.folder = key;
		this.space.selected = null;
		this.space.picked = [];
	}

	/** J, K, Down and Up: the message after or before the one open. */
	step(by: number): void {
		if (!this.order.length) return;
		const at = this.space.selected ? this.order.indexOf(this.space.selected) : -1;
		const next = this.order[Math.max(0, Math.min(this.order.length - 1, at < 0 ? 0 : at + by))];
		this.pk.choose([next], next);
	}

	// ── Writing ─────────────────────────────────────────────────────────────

	/** What's being written, in place of the message open. */
	writing = $state<Writing | null>(null);

	/** The one message the action is for: the one open, while only it is selected. */
	#one = () => (this.pk.many ? undefined : this.by_id.get(this.space.selected ?? ''));

	#writer(account: string): Writing {
		return new Writing(account, (id) => (this.space.writing = id));
	}

	/** C: New Message, from the folder shown's account, else the first with mail; `to`, To's text. */
	compose(to = ''): void {
		const account = this.folder?.account ?? folders.list[0]?.account ?? '';
		// With no account's mail there's no From: say where to turn it on, rather than writing a
		// message that can't be sent.
		if (!account) {
			report('info', rpt('No account has mail yet: turn on Mail for one in Preferences › Connections › Accounts.'));
			return;
		}
		void this.closeWriting().then(() => {
			this.writing = this.#writer(account);
			this.writing.to = to;
			this.space.writing = '';
		});
	}

	/** R, Shift+R and F: the engine makes the draft, its recipients, subject and quote (or the
	    message attached), and it's opened to go on with. */
	async answer(how: 'reply' | 'all' | 'forward'): Promise<void> {
		const m = this.#one();
		if (!m) return;
		await this.closeWriting();
		const id = await startDraft(how === 'forward' ? { forward: m.id } : { reply_to: m.id, reply_all: how === 'all' });
		if (id) await this.editDraft(id, how !== 'forward');
	}

	/** A draft, to go on with: from Drafts (Enter, double-click, Edit), or opened again. */
	async editDraft(id: string, fresh = false): Promise<void> {
		if (this.writing?.draft === id) return;
		await this.closeWriting();
		const m = await engineCall<FullMessage>('GET', `/api/mail/${encodeURIComponent(id)}`, undefined, { quiet: true });
		if (!m) return void (this.space.writing = null);
		const w = this.#writer(m.account);
		w.fill(m, fresh);
		this.writing = w;
		this.space.writing = id;
	}

	/** Close, keeping the draft. */
	async closeWriting(): Promise<void> {
		const w = this.writing;
		if (!w) return;
		await w.save();
		if (this.writing !== w) return;
		this.writing = null;
		this.space.writing = null;
	}

	async sendWriting(): Promise<void> {
		const w = this.writing;
		if (!w || !(await w.send()) || this.writing !== w) return;
		this.writing = null;
		this.space.writing = null;
	}

	async discardWriting(): Promise<void> {
		const w = this.writing;
		if (!w) return;
		this.writing = null;
		this.space.writing = null;
		await w.discard();
	}

	// ── Changing messages ───────────────────────────────────────────────────

	/** What a change acts on: the messages given, else what's selected. */
	#list = (list?: MailMessage[]) => list ?? this.chosen;

	/** The message to open once these go from the list: the next after them, else before. */
	#after(list: MailMessage[]): string | null {
		const gone = new Set(list.map((m) => m.id));
		const last = Math.max(...list.map((m) => this.order.indexOf(m.id)));
		return this.order.slice(last + 1).find((id) => !gone.has(id)) ?? [...this.order.slice(0, last)].reverse().find((id) => !gone.has(id)) ?? null;
	}

	async #change(list: MailMessage[], change: MessageChange, name: string, leaving = false): Promise<void> {
		if (!list.length) return;
		const next = leaving ? this.#after(list) : null;
		if (!(await updateMessages(list.map((m) => m.id), change, name))) return;
		if (leaving) this.pk.choose(next ? [next] : [], next ?? undefined);
		await this.load();
	}

	/** M: read, or unread when every one is read already. */
	toggleRead(list = this.#list()): Promise<void> {
		const read = !list.every((m) => m.read);
		return this.#change(list, { read }, read ? t('Mark as Read') : t('Mark as Unread'));
	}

	/** S: flagged, or not when every one is already. */
	toggleFlag(list = this.#list()): Promise<void> {
		const flagged = !list.every((m) => m.flagged);
		return this.#change(list, { flagged }, flagged ? t('Flag') : t('Remove Flag'));
	}

	/** To an account's folder (by path or role): each message only within its own account. */
	moveTo(list: MailMessage[], account: string, folder: string, name = t('Move Messages')): Promise<void> {
		const moving = list.filter((m) => m.account === account && m.folder !== folderOf(account, folder)?.id);
		return this.#change(moving, { folder }, name, true);
	}

	/** E: to each one's Archive (Gmail's All Mail, where there's no Archive). */
	archive(list = this.#list()): Promise<void> {
		return this.#change(list.filter((m) => !this.#inRole(m, 'archive')), { folder: 'archive' }, t('Archive'), true);
	}

	junk(list = this.#list()): Promise<void> {
		return this.#change(list.filter((m) => !this.#inRole(m, 'junk')), { folder: 'junk' }, t('Junk'), true);
	}

	#inRole = (m: MailMessage, role: string) => folderOf(m.account, role)?.id === m.folder;

	/** X and Delete: to the Trash, or for good from it, which asks first. */
	remove(list = this.#list()): void {
		if (!list.length) return;
		const forGood = list.filter((m) => this.#inRole(m, 'trash') || !folderOf(m.account, 'trash'));
		const go = async () => {
			const next = this.#after(list);
			if (!(await deleteMessages(list.map((m) => m.id)))) return;
			this.pk.choose(next ? [next] : [], next ?? undefined);
			await this.load();
		};
		if (!forGood.length) return void go();
		this.asking = {
			title: t(['Delete {n} message for good?', 'Delete {n} messages for good?'], { n: forGood.length }),
			description: tip("Deleted from the Trash, it's gone from its server too. This can't be undone."),
			label: t('Delete'),
			go
		};
	}

	/** Mark All as Read: every unread message in a folder. */
	async markAllRead(f: MailFolder): Promise<void> {
		const unread = await findMessages({ accounts: [f.account], folder: f.id, unread: true }, 0);
		if (!unread?.length) return;
		await updateMessages(unread.map((m) => m.id), { read: true }, t('Mark All as Read'));
		await this.load();
	}

	/** Empty Trash deletes what's in it for good, asking first; Empty Junk moves it to the Trash. */
	async empty(f: MailFolder): Promise<void> {
		const all = await findMessages({ accounts: [f.account], folder: f.id }, 0);
		if (!all?.length) return;
		const go = async () => {
			await deleteMessages(all.map((m) => m.id));
			await this.load();
		};
		if (f.role !== 'trash') return void go();
		this.asking = {
			title: t(['Empty the Trash of {n} message?', 'Empty the Trash of {n} messages?'], { n: all.length }),
			description: tip("They're deleted from the server for good. This can't be undone."),
			label: t('Empty Trash'),
			go
		};
	}
}
