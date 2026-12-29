/* A post being written in the Sites editor (docs/editors/sites/writing-and-undo.md): its record,
   read once and then changed here a field at a time, each change sent a moment after typing
   settles as one Update Record, an undo step (the Database editor's `updateRecord`). Read again
   when its record changes elsewhere and nothing typed here is waiting. */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { getRecord, updateRecord, type DbRecord } from '../database/database.svelte.ts';

/** How long typing rests before what's typed is sent. */
const SETTLE = 700;

/** The fields JIG reads of a post (docs/library/sites/posts.md), as the writer edits them. */
export interface PostFields {
	title: string;
	body: string;
	summary: string;
	tags: string[];
	date: string;
	template: string;
	unlisted: boolean;
}

const text = (v: unknown) => (typeof v === 'string' ? v : v == null ? '' : String(v));

/** A record's fields as the writer edits them: its tags a list, however they're kept. */
export function fieldsOf(r: Record<string, unknown>): PostFields {
	const tags = Array.isArray(r.tags) ? r.tags.map(text) : text(r.tags).split(',').map((x) => x.trim()).filter(Boolean);
	return {
		title: text(r.title), body: text(r.body), summary: text(r.summary), tags, date: text(r.date),
		template: text(r.template), unlisted: r.unlisted === true
	};
}

export class PostDraft {
	readonly id: string;
	record = $state.raw<DbRecord | null>(null);
	fields = $state<PostFields>(fieldsOf({}));
	/** Every field of the record, those typed here over it, for its template's parameters. */
	values = $state.raw<Record<string, unknown>>({});
	/** Couldn't be read: deleted, or the database is away. */
	missing = $state(false);
	#waiting: Record<string, unknown> = {};
	#timer: ReturnType<typeof setTimeout> | undefined;
	#stop: () => void;

	constructor(id: string) {
		this.id = id;
		void this.read();
		this.#stop = onDataChange((c) => {
			if ((c.what === 'database' && (!c.id || c.id === id)) || c.what === '*') {
				if (!Object.keys(this.#waiting).length) void this.read();
			}
		});
	}

	async read(): Promise<void> {
		const r = await getRecord(this.id).catch(() => null);
		this.missing = !r;
		if (!r || Object.keys(this.#waiting).length) return;
		this.record = r;
		this.fields = fieldsOf(r);
		this.values = r;
	}

	/** A field changed: shown at once, sent once typing settles (`now`, at once). */
	set<K extends keyof PostFields>(key: K, value: PostFields[K], now = false): void {
		this.fields[key] = value;
		this.#waiting[key] = key === 'date' ? (value ? { $datetime: value } : null) : key === 'template' ? value || null : value;
		clearTimeout(this.#timer);
		if (now) void this.flush();
		else this.#timer = setTimeout(() => void this.flush(), SETTLE);
	}

	/** A field of the user's own changed, one its template asks for, sent once typing settles;
	    empty takes it off the record, so the parameter's default is what's drawn. */
	setField(key: string, value: unknown): void {
		const got = value === '' ? null : value;
		this.values = { ...this.values, [key]: got };
		this.#waiting[key] = got;
		clearTimeout(this.#timer);
		this.#timer = setTimeout(() => void this.flush(), SETTLE);
	}

	/** What's waiting sent now, one step. */
	async flush(): Promise<void> {
		clearTimeout(this.#timer);
		const changes = this.#waiting;
		this.#waiting = {};
		if (!this.record || !Object.keys(changes).length) return;
		const name = 'title' in changes && Object.keys(changes).length === 1 ? t('Rename Post') : t('Change Post');
		const got = await updateRecord(this.record, changes, name);
		if (got) {
			this.record = got;
			// What's typed since is still ahead of the record.
			this.values = { ...got, ...this.#waiting };
		}
	}

	/** Sent what's waiting, and stopped following. */
	close(): void {
		void this.flush();
		this.#stop();
	}
}
