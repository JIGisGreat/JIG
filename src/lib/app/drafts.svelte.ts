/* Documents saved by hand (docs/editors/window/saving-and-undo.md#saving) besides workflows and
   texts, which keep their own: prompts, skills and widgets. Each one an editor has opened is a
   `Draft`, the document as it's being edited and as it was last saved. Its changes are undo steps
   of the draft alone, and only Save (or autosave) writes it, as a workflow's do.

   A kind gives the fields that make its document (everything else the engine sends, such as
   when it was saved or what uses it, isn't edited) and how to write them. Drafts last the
   session, so an undo step can always find its draft, and the engine's version replaces one
   only while it has nothing unsaved. */

import { toast } from '#lib/state/toast.svelte.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { history } from './undo.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { reconcile } from '#lib/utils/reconcile.ts';

export interface DraftKind<T extends object> {
	/** "Prompt", for the history and the window's lists of unsaved documents. */
	label: string;
	/** Write the fields that changed (all of them when it was changed elsewhere meanwhile);
	    resolves to the document as saved, or null when it wasn't. `quiet`: a save nobody asked
	    for, which never asks anything. */
	write: (key: string, changes: Partial<T>, doc: T, quiet: boolean) => Promise<T | null>;
}

/** A copy through JSON, which reads through the state's proxies: a snapshot copies each value
    through `structuredClone`, slow for a widget's 301 components (src/CLAUDE.md). */
const plain = <V>(v: V): V => (v === undefined ? v : JSON.parse(JSON.stringify(v)));
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Edits a field is still holding back while it settles (a typed value's pause), by the key of
    the document they were made in. Saving, reverting or leaving the document flushes them first,
    so nothing typed is lost or lands on another document. */
const held = new Map<string, Set<() => void>>();

/** A field holds an edit for the document `key`: `flush` applies it now. Returns what lets it go
    (when it's applied, or dropped). */
export function holdEdit(key: string, flush: () => void): () => void {
	let set = held.get(key);
	if (!set) held.set(key, (set = new Set()));
	set.add(flush);
	return () => {
		set.delete(flush);
		if (!set.size && held.get(key) === set) held.delete(key);
	};
}

/** Apply the edits held for the document `key` at once. */
export function flushEdits(key: string | null | undefined): void {
	const set = key ? held.get(key) : undefined;
	if (!key || !set) return;
	held.delete(key);
	for (const flush of [...set]) flush();
}

export class Draft<T extends object> {
	/** The document as edited: editors read and draw this. */
	doc = $state() as T;
	/** As last saved, loaded or written. */
	saved = $state.raw() as T;
	saving = $state(false);
	/** The engine's version changed while this had unsaved changes: saving replaces it. */
	elsewhere = $state(false);
	dirty = $derived(!same(this.doc, this.saved));

	constructor(
		readonly key: string,
		readonly kind: DraftKind<T>,
		doc: T
	) {
		this.saved = plain(doc);
		this.doc = plain(doc);
	}

	get name(): string {
		return String((this.doc as { name?: unknown }).name ?? '');
	}

	/** Only what differs is set, so what reads the rest isn't worked out again: a property of
	    one of a widget's 301 components, not all of them (B90). */
	private assign(fields: Partial<T>): void {
		const doc = this.doc as Record<string, unknown>;
		for (const [k, v] of Object.entries(plain(fields) as Record<string, unknown>)) {
			const now = reconcile(doc[k], v);
			if (now !== doc[k] || !(k in doc)) doc[k] = now;
		}
	}

	/** The document made `to` by changing only what differs; `reconcile` gives `to` back when it
	    can't be done in place, which is put where the document was. */
	private become(to: T): void {
		const now = reconcile(this.doc, to) as T;
		if (now !== this.doc) this.doc = now;
	}

	private now(keys: string[]): Partial<T> {
		const doc = this.doc as Record<string, unknown>;
		return Object.fromEntries(keys.map((k) => [k, plain(doc[k])])) as Partial<T>;
	}

	private step(name: string, before: Partial<T>, after: Partial<T>, deletes = false): void {
		history.push({
			name,
			deletes,
			undo: () => this.assign(before),
			redo: () => this.assign(after),
			where: () => this.name
		});
	}

	/** Change fields as an undo step; undoing puts back what they were. `deletes` is for a change
	    that deleted something (its sound). */
	change(fields: Partial<T>, step: string, deletes = false): void {
		this.settle();
		const before = this.now(Object.keys(fields));
		const after = plain(fields);
		if (same(before, after)) return;
		this.assign(after);
		this.step(step, before, after, deletes);
	}

	private typing: { name: string; before: Partial<T>; timer: ReturnType<typeof setTimeout> } | null = null;

	/** Change a field as it's typed: shown at once, and one undo step once typing settles (the
	    text field keeps its own undo meanwhile). */
	type(fields: Partial<T>, step: string): void {
		if (this.typing && this.typing.name !== step) this.settle();
		this.typing ??= { name: step, before: this.now(Object.keys(fields)), timer: undefined as never };
		clearTimeout(this.typing.timer);
		this.assign(fields);
		this.typing.timer = setTimeout(() => this.settle(), 1000);
	}

	/** What's being typed becomes its undo step now. */
	settle(): void {
		const t = this.typing;
		if (!t) return;
		this.typing = null;
		clearTimeout(t.timer);
		const after = this.now(Object.keys(t.before));
		if (!same(t.before, after)) this.step(t.name, t.before, after);
	}

	/** Write it. Saving isn't an undo step, and needs nothing unsaved to do nothing. `quiet`
	    (autosave) says nothing when it's saved. */
	async save(quiet = false): Promise<boolean> {
		flushEdits(this.key);
		this.settle();
		if (!this.dirty && !this.elsewhere) return true;
		if (this.saving) return false;
		const doc = plain(this.doc);
		const was = this.saved as Record<string, unknown>;
		const all = this.elsewhere;
		const changes = Object.fromEntries(
			Object.entries(doc as Record<string, unknown>).filter(([k, v]) => all || !same(v, was[k]))
		) as Partial<T>;
		this.saving = true;
		try {
			const done = await this.kind.write(this.key, changes, doc, quiet);
			if (!done) return false;
			this.saved = plain(done);
			this.elsewhere = false;
			// What was typed while it saved stays unsaved; what was saved is now the same.
			if (same(plain(this.doc), doc)) this.become(plain(done));
			if (!quiet) toast.success(rpt('Saved “{name}”', { name: this.name }), 2000);
			return true;
		} finally {
			this.saving = false;
		}
	}

	/** Drop the unsaved changes (Blender's Revert). Not an undo step, as reverting a file isn't. */
	revert(): void {
		flushEdits(this.key);
		this.settle();
		this.become(plain(this.saved));
		this.elsewhere = false;
	}

	/** Drop the unsaved changes for the engine's version (Reload, when it was changed
	    elsewhere). */
	reload(fresh: T): void {
		this.saved = plain(fresh);
		this.revert();
	}

	/** The engine's version: taken when there's nothing unsaved, else only noted. */
	adopt(fresh: T): void {
		if (same(fresh, this.saved)) return;
		if (this.dirty) {
			this.elsewhere = true;
			return;
		}
		this.saved = plain(fresh);
		this.become(plain(fresh));
		this.elsewhere = false;
	}
}

/** Every draft opened this session, by key: a prompt's `prompt:…`, a widget's `widget:…`. */
const drafts = $state<Record<string, Draft<object>>>({});

/** The draft for a document, made from `doc` (its fields) the first time. */
export function draftFor<T extends object>(key: string, kind: DraftKind<T>, doc: () => T): Draft<T> {
	// Kept after the editor that opened it goes (the Layout Editor makes it in an effect).
	drafts[key] ??= unowned(() => new Draft(key, kind, doc())) as unknown as Draft<object>;
	return drafts[key] as unknown as Draft<T>;
}

/** The draft for a document, if one was opened. */
export const findDraft = <T extends object>(key: string | null | undefined): Draft<T> | undefined =>
	key ? (drafts[key] as unknown as Draft<T> | undefined) : undefined;

/** It was deleted: there's nothing left to save. */
export function dropDraft(key: string): void {
	delete drafts[key];
}

/** Drafts with unsaved changes. */
export const unsavedDrafts = (): Draft<object>[] => Object.values(drafts).filter((d) => d.dirty);
