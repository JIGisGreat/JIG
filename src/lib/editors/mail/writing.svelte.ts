/* A message being written in the Mail editor (docs/editors/mail.md#writing): New Message, a reply
   or a forward, saved to the account's Drafts as it's typed, two seconds after the last change,
   each save replacing the draft before it (the engine keeps its attachments and its place in a
   thread, `operations/mail_sending.py`). A reply or a forward is saved at once, so the engine
   makes its recipients, subject and quote, and the editor opens that draft. Sending can't be
   undone; Discard sends the draft to the Trash, an undo step as any delete there is. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { deleteMessages, getMessage, type Address, type Attachment, type FullMessage } from './mail.svelte.ts';

/** How long after the last change what's written is saved, in milliseconds. */
export const PAUSE = 2000;

type Outgoing = {
	account: string;
	to: string;
	cc: string;
	bcc: string;
	subject: string;
	text: string;
	attachments: string[];
	drop_attachments: string[];
	draft: string;
};

/** A reply or a forward made a draft, by the engine: its recipients, subject and quote. */
export async function startDraft(start: { reply_to?: string; reply_all?: boolean; forward?: string }): Promise<string | null> {
	const got = await engineCall<{ id: string }>('POST', '/api/mail/draft', start, { record: 'mail' });
	return got?.id || null;
}

/** People as To's text: `Ana Lima <ana@example.com>, "Lee, Sam" <sam@lee.ca>`. */
export function peopleText(list: Address[]): string {
	return list
		.map((p) => {
			if (!p.name || p.name === p.address) return p.address;
			const name = /[",;<>@()]/.test(p.name) ? `"${p.name.replace(/(["\\])/g, '\\$1')}"` : p.name;
			return `${name} <${p.address}>`;
		})
		.join(', ');
}

export type WritingStatus = 'new' | 'changed' | 'saving' | 'saved' | 'failed' | 'sending';

export class Writing {
	account = $state('');
	to = $state('');
	cc = $state('');
	bcc = $state('');
	subject = $state('');
	text = $state('');
	/** Cc and Bcc shown: once asked for, or when they have someone. */
	copies = $state(false);
	/** Files to attach, by path, until the next save puts them in the draft. */
	files = $state<string[]>([]);
	/** The draft's own attachments. */
	kept = $state<Attachment[]>([]);
	/** The draft's id in Drafts; empty until it's first saved. */
	draft = $state('');
	status = $state<WritingStatus>('new');

	/** Called with the draft's id each time it's saved, for the area to open it again. */
	readonly #onsaved: (id: string) => void;
	/** The draft's attachments taken off, until the next save leaves them out. */
	#dropped: string[] = [];
	#edits = 0;
	#saved = 0;
	#timer: ReturnType<typeof setTimeout> | undefined;
	#chain: Promise<boolean> = Promise.resolve(true);
	/** Saved, but not found in Drafts after (its folder couldn't be synced): a save now would
	    add another draft rather than replace it, so it's saved again only when asked. */
	#unplaced = false;

	constructor(account: string, onsaved: (id: string) => void) {
		this.account = account;
		this.#onsaved = onsaved;
	}

	/** A draft, as Get Message gives it, to go on with; a reply's or forward's starts above its
	    quote. */
	fill(m: FullMessage, fresh = false): void {
		this.account = m.account;
		this.to = peopleText(m.to);
		this.cc = peopleText(m.cc);
		this.bcc = peopleText(m.bcc ?? []);
		this.copies = !!(this.cc || this.bcc);
		this.subject = m.subject;
		this.text = fresh ? `\n\n${m.text}` : m.text;
		this.kept = m.attachments;
		this.draft = m.id;
		this.status = 'saved';
	}

	get busy(): boolean {
		return this.status === 'saving' || this.status === 'sending';
	}

	/** Nothing written: there's nothing to save. */
	get empty(): boolean {
		return ![this.to, this.cc, this.bcc, this.subject, this.text].some((x) => x.trim()) && !this.files.length && !this.kept.length;
	}

	/** Something changed: saved after a pause. */
	changed(): void {
		this.#edits++;
		this.status = 'changed';
		clearTimeout(this.#timer);
		if (!this.#unplaced) this.#timer = setTimeout(() => void this.save(), PAUSE);
	}

	attach(paths: string[]): void {
		const fresh = paths.filter((p) => !this.files.includes(p));
		if (!fresh.length) return;
		this.files = [...this.files, ...fresh];
		this.changed();
	}

	unattach(path: string): void {
		this.files = this.files.filter((p) => p !== path);
		this.changed();
	}

	/** One of the draft's own attachments taken off. */
	drop(name: string): void {
		this.kept = this.kept.filter((a) => a.name !== name);
		this.#dropped.push(name);
		this.changed();
	}

	/** Save now what's changed, after any save under way. */
	save(): Promise<boolean> {
		clearTimeout(this.#timer);
		this.#chain = this.#chain.then(() => this.#saveNow());
		return this.#chain;
	}

	#outgoing(files: string[], dropped: string[]): Outgoing {
		return {
			account: this.account, to: this.to, cc: this.cc, bcc: this.bcc, subject: this.subject, text: this.text,
			attachments: files, drop_attachments: dropped, draft: this.draft
		};
	}

	async #saveNow(): Promise<boolean> {
		const at = this.#edits;
		if (at === this.#saved || this.empty) return true;
		const files = [...this.files];
		const dropped = [...this.#dropped];
		this.status = 'saving';
		const got = await engineCall<{ id: string }>('POST', '/api/mail/draft', this.#outgoing(files, dropped), { record: 'mail' });
		if (!got) {
			this.status = 'failed';
			return false;
		}
		this.#saved = at;
		this.#dropped = this.#dropped.filter((n) => !dropped.includes(n));
		this.#unplaced = !got.id;
		if (got.id) {
			this.draft = got.id;
			this.#onsaved(got.id);
		} else {
			this.draft = '';
			report('warning', rpt('Saved in Drafts, but not found there yet: changes are saved again when you save'));
		}
		if (files.length && got.id) {
			// The files are in the draft now, as its own attachments.
			const now = await getMessage(got.id);
			this.files = this.files.filter((p) => !files.includes(p));
			if (now) this.kept = now.attachments.filter((a) => !this.#dropped.includes(a.name));
		}
		this.status = this.#edits === at ? 'saved' : 'changed';
		return true;
	}

	/** Send it (Ctrl+Enter), once any save under way is done; true once it's gone. */
	async send(): Promise<boolean> {
		if (this.status === 'sending') return false;
		clearTimeout(this.#timer);
		await this.#chain;
		const files = [...this.files];
		const before = this.status;
		this.status = 'sending';
		const got = await engineCall<{ recipients: Address[] }>('POST', '/api/mail/send', this.#outgoing(files, [...this.#dropped]), { record: 'mail' });
		if (!got) {
			this.status = before;
			return false;
		}
		this.#saved = this.#edits;
		report('info', rpt(['Sent “{subject}” to {n} person', 'Sent “{subject}” to {n} people'], { subject: this.subject || rpt('(No subject)'), n: got.recipients.length }));
		return true;
	}

	/** Discard: the draft to the Trash, once any save under way is done. */
	async discard(): Promise<void> {
		clearTimeout(this.#timer);
		this.#saved = this.#edits;
		await this.#chain;
		if (this.draft) await deleteMessages([this.draft]);
	}
}
