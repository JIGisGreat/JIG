/* A layout's draft (layouts.svelte.ts): what the Layout Editor edits and saves by hand
   (docs/editors/window/saving-and-undo.md#saving), the layout as the draft has it, and running
   what's being built. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { askEither } from '#lib/app/asking.svelte.ts';
import { draftFor, findDraft, type Draft, type DraftKind } from '#lib/app/drafts.svelte.ts';
import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { ApiError, message } from '#lib/app/errors.ts';
import { findLayout, put, layoutId, type DataSource, type LayoutInfo } from './layouts.svelte.ts';
import { sourceKey } from './layout-types.ts';
import { targetOf } from './source-targets.svelte.ts';
import type { Starter } from './instance.svelte.ts';

const call = <T>(method: string, path: string, body?: unknown) => engineCall<T>(method, path, body);
const plain = <T>(v: T): T => $state.snapshot(v) as T;

/** What the Layout Editor edits: everything but its id, the time it was saved and what its
    data sources' workflows take, which come from the engine (`targetOf`). */
export type LayoutDoc = Omit<LayoutInfo, 'key' | 'id' | 'type' | 'updated' | 'editing' | 'sources' | 'revision'> & { sources: DataSource[] };

export const layoutDoc = (w: LayoutInfo): LayoutDoc => ({
	name: w.name,
	description: w.description ?? '',
	catalogue: w.catalogue ?? null,
	icon: w.icon ?? null,
	w: w.w,
	h: w.h,
	fit: w.fit,
	page: plain(w.page ?? null),
	theme: w.theme ?? null,
	side: w.side ?? 'light',
	parameters: plain(w.parameters),
	outputs: plain(w.outputs ?? []),
	events: plain(w.events ?? []),
	sources: w.sources.map(({ target: _t, ...s }) => plain(s)),
	components: plain(w.components),
	pages: plain(w.pages ?? []),
	template: w.template ?? null,
	surface: plain(w.surface ?? {}),
	project: w.project ?? null,
	asset: !!w.asset,
	tags: [...(w.tags ?? [])],
	author: w.author ?? '',
	licence: w.licence ?? '',
	copyright: w.copyright ?? ''
});

/** The revision of the saved layout each draft's edits are on, by key: a Web Template's save
    expects it, so one made before another window renamed a parameter (and its posts' fields)
    isn't written over that unseen (docs/architecture/operations/how-it-works.md#whole-document-writes). */
const seen = new Map<string, string>();
/** The revision found saved elsewhere that each draft's Auto Save has warned of, said once. */
const warned = new Map<string, string>();

/** Run `job`, an engine operation that rewrites the saved layout `key` with what its draft
    takes too (a rename): a draft that was current before it still is. */
export async function rewriting<T>(key: string, job: () => Promise<T>): Promise<T> {
	const current = seen.get(key) === findLayout(key)?.revision;
	const done = await job();
	const now = findLayout(key)?.revision;
	if (current && now) seen.set(key, now);
	return done;
}

async function writeLayout(key: string, changes: Partial<LayoutDoc>, expect?: string): Promise<LayoutDoc | null> {
	const query = expect ? `?expect=${encodeURIComponent(expect)}` : '';
	const done = await engineCall<LayoutInfo>('PATCH', `/api/layouts/${layoutId(key)}${query}`, changes, { quiet: true, rethrow: true });
	if (!done) return null;
	put(done);
	if (done.revision) seen.set(key, done.revision);
	warned.delete(key);
	return layoutDoc(done);
}

/** A Web Template changed elsewhere since the draft was read: Overwrite it or Reload it. */
async function changedElsewhere(key: string, doc: LayoutDoc, quiet: boolean, found: string): Promise<LayoutDoc | null> {
	const name = doc.name;
	if (quiet) {
		if (warned.get(key) !== found) report('warning', rpt('“{name}” was changed elsewhere, so it wasn\'t saved. Save it to choose between that version and yours.', { name }));
		warned.set(key, found);
		return null;
	}
	const choice = await askEither({
		title: rpt('“{name}” changed elsewhere', { name }),
		description: rpt('Another tab, an agent or a node saved “{name}” since you opened it. Overwrite replaces that version with yours; Reload shows that version and discards your unsaved changes.', { name }),
		label: rpt('Overwrite'),
		other: rpt('Reload')
	});
	try {
		if (choice === 'first') return await writeLayout(key, doc);
		if (choice !== 'other') return null;
		const fresh = await engineCall<LayoutInfo>('GET', `/api/layouts/${layoutId(key)}`);
		if (!fresh) return null;
		put(fresh);
		if (fresh.revision) seen.set(key, fresh.revision);
		findDraft<LayoutDoc>(key)?.reload(layoutDoc(fresh));
	} catch (e) {
		report('error', message(e));
	}
	return null;
}

const LAYOUT: DraftKind<LayoutDoc> = {
	get label() {
		return t('Layout');
	},
	async write(key, changes, doc, quiet) {
		const expect = findLayout(key)?.type === 'web_template' ? seen.get(key) : undefined;
		try {
			return await writeLayout(key, changes, expect);
		} catch (e) {
			if (e instanceof ApiError && e.code === 'changed') return changedElsewhere(key, doc, quiet, String(e.info.revision ?? ''));
			report('error', message(e));
			return null;
		}
	}
};

/** The layout's draft, made from the saved one the first time; later, the engine's version
    replaces it while it has nothing unsaved. */
export function layoutDraft(w: LayoutInfo): Draft<LayoutDoc> {
	const was = findDraft<LayoutDoc>(w.key);
	if (was) {
		const fresh = layoutDoc(w);
		was.adopt(fresh);
		// Its edits are on this version only if the draft has taken it.
		if (w.revision && JSON.stringify(fresh) === JSON.stringify(was.saved)) seen.set(w.key, w.revision);
		return was;
	}
	if (w.revision) seen.set(w.key, w.revision);
	return draftFor(w.key, LAYOUT, () => layoutDoc(w));
}

/** The layout as its draft has it, for the Layout Editor: changes to it go to the draft. */
export function editedLayout(saved: LayoutInfo, draft: Draft<LayoutDoc>): LayoutInfo {
	const known = new Map(saved.sources.map((s) => [sourceKey(s), s.target]));
	const doc = draft.doc;
	return {
		...doc,
		key: saved.key,
		id: saved.id,
		type: saved.type,
		updated: saved.updated,
		editing: true,
		sources: doc.sources.map((s) => ({ ...s, target: targetOf(sourceKey(s), known) }))
	};
}

/** The editor's canvas: the layout's own endpoint, with each data source as the draft has it,
    so what's being built runs as it is (the node editor runs its unsaved workflow, too). A
    widget shown inside it runs its sources through its own endpoint. */
export const previewStarter = (w: LayoutInfo): Starter => (source, inputs, manual, path, inner) => {
	// A widget shown inside it runs through its own, as it's saved.
	if (path?.length && inner) return { path: `/api/layouts/${inner.id}/sources/${source}/run`, body: { inputs, manual } };
	const s = w.sources.find((x) => x.id === source);
	const unsaved = s && w.editing ? (({ target: _t, ...rest }) => plain(rest))(s) : undefined;
	return { path: `/api/layouts/${w.id}/sources/${source}/run`, body: { inputs, manual, ...(unsaved ? { source: unsaved } : {}) } };
};

/** A layout's name as the Layout Editor has it, saved or not; undefined for one it hasn't. */
export const editedName = (key: string | null | undefined): string | undefined => findDraft<LayoutDoc>(key)?.doc.name ?? findLayout(key)?.name;

/** Whether a layout has changes the Layout Editor hasn't saved. */
export const unsavedLayout = (key: string | null | undefined): boolean => !!findDraft<LayoutDoc>(key)?.dirty;

/** A layout's unsaved changes saved, so what's published is what's shown
    (docs/library/sites/publishing.md#publishing-a-page): true once nothing is left unsaved. */
export async function savedLayout(key: string | null | undefined): Promise<boolean> {
	const draft = findDraft<LayoutDoc>(key);
	return !draft?.dirty || (await draft.save(true));
}
