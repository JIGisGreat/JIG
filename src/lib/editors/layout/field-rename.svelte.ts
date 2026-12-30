/* A List parameter's Item Field renamed
   (docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field): the engine's
   Rename Item Field renames it in the saved layout and in every value already given the parameter,
   and it's one undo step, which renames it back. A layout being edited with unsaved changes has its
   draft renamed in the same step, so saving it keeps the rename: the parameter and the Item
   bindings under a Repeat over it, which the engine renames in the saved copy only. Every other
   layout with unsaved changes is sent with the rename, and the engine gives back those it renamed,
   which their drafts take in the same step too: what a rename changes is the engine's to say. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { findDraft, unsavedDrafts, type Draft } from '#lib/app/drafts.svelte.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import { history, type Step } from '#lib/app/undo.svelte.ts';
import { renamedField, renamedItemBindings } from '#lib/graph/list-items.ts';
import { rewriting, type LayoutDoc } from './draft.svelte.ts';
import { findLayout, LAYOUT_PREFIX, loadLayoutDoc, updateLayout, type LayoutInfo, type LayoutParameter } from './layouts.svelte.ts';
import type { LayoutComponent, LayoutPage } from './layout-types.ts';

/** What of a draft a rename can change, as the engine gives it back. */
type DraftParts = Pick<LayoutDoc, 'parameters' | 'components' | 'pages'>;

/** What was sent for each draft, as JSON, to tell whether it changed while the request was out. */
const serialized = (d: Draft<LayoutDoc>) => JSON.stringify({ parameters: d.doc.parameters, components: d.doc.components, pages: d.doc.pages });

interface Renamed {
	layout: string;
	parameter: string;
	from: string;
	to: string;
	/** The drafts sent that the rename changed, by key. */
	drafts?: Record<string, DraftParts>;
}

const plain = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();
const copy = <V>(v: V): V => JSON.parse(JSON.stringify(v));

/** Every other layout with unsaved changes: the engine renames them as it renames the saved ones. */
const otherDrafts = (own: string): Draft<LayoutDoc>[] =>
	(unsavedDrafts() as Draft<LayoutDoc>[]).filter((d) => d.key.startsWith(LAYOUT_PREFIX) && d.key !== own);

/** The engine's rename, its layout shown again at once rather than when the announcement comes;
    `drafts` are sent to be renamed too, and given back in its answer. `sentParts` takes what was
    sent for each, by key. */
async function renamed(w: LayoutInfo, parameter: string, from: string, to: string, drafts: Draft<LayoutDoc>[] = [], sentParts?: Record<string, string>): Promise<Renamed | null> {
	const sent = Object.fromEntries(drafts.map((d) => [d.key, copy({ parameters: d.doc.parameters, components: d.doc.components, pages: d.doc.pages })]));
	if (sentParts) for (const d of drafts) sentParts[d.key] = serialized(d);
	return rewriting(w.key, async () => {
		const done = await engineCall<Renamed>('POST', `/api/layouts/${w.id}/item-fields/rename`, { parameter, from, to, drafts: sent });
		if (done) await loadLayoutDoc(w.id);
		return done;
	});
}

/** The engine's rename as an undo step, into `into`, and each of `drafts` it renamed taking it
    as a step of its own there, so undoing the whole puts the drafts back as they were. Undo and
    redo rename the saved copies alone: the drafts' steps undo and redo themselves. */
async function renameStep(w: LayoutInfo, parameter: string, from: string, to: string, name: string, into: Step[] | null, drafts: Draft<LayoutDoc>[] = []): Promise<void> {
	const sentParts: Record<string, string> = {};
	const done = await renamed(w, parameter, from, to, drafts, sentParts);
	if (!done) return;
	history.push(
		{
			name,
			undo: async () => void (await renamed(w, parameter, done.to, done.from)),
			redo: async () => void (await renamed(w, parameter, done.from, done.to))
		},
		into
	);
	for (const [key, parts] of Object.entries(done.drafts ?? {})) {
		const draft = findDraft<LayoutDoc>(key);
		// A draft edited while the request was out would lose that edit to the renamed copy sent
		// before it: it's left as it is, still marked changed, and saving checks it.
		if (draft && serialized(draft) === sentParts[key]) history.within(into, () => draft.change(parts, name));
	}
}

/** The draft's changes for the parameter `p` with `from` renamed `to`: the parameter's fields and
    Default, and the components' (and a Layout's other pages') Item bindings, the twin of what
    the engine does to the saved copy. */
function draftRename(w: LayoutInfo, p: LayoutParameter, from: string, to: string): Record<string, unknown> {
	const mine = new Set([p.id]);
	const changes: Record<string, unknown> = {
		parameters: $state.snapshot(w.parameters).map((x) =>
			x.id === p.id ? { ...x, fields: (p.fields ?? []).map((f) => (f.name === from ? { ...f, name: to } : f)), default: renamedField(p.default, from, to) } : x
		)
	};
	const components: LayoutComponent[] = renamedItemBindings(w.components, mine, from, to);
	if (components !== w.components) changes.components = $state.snapshot(components);
	const pages = (w.pages ?? []).map((pg): LayoutPage => {
		const got = pg.id === w.onPage ? pg.components : renamedItemBindings(pg.components, mine, from, to);
		return got === pg.components ? pg : { ...pg, components: got };
	});
	if (pages.some((pg, i) => pg !== w.pages?.[i])) changes.pages = $state.snapshot(pages);
	return changes;
}

/** Rename the field `from` of `w`'s List parameter `p` to `to`, as one undo step: where the saved
    layout has it, by the engine, in every value given the parameter; one only in the draft (a
    parameter or field not saved yet) has no values elsewhere, so only the draft changes. */
export async function renameItemField(w: LayoutInfo, p: LayoutParameter, from: string, to: string): Promise<void> {
	const name = t('Rename Field');
	const local = draftRename(w, p, from, to);
	const saved = findLayout(w.key)?.parameters.find((x) => x.id === p.id);
	if (!saved?.fields?.some((f) => plain(f.name) === plain(from))) {
		await updateLayout(w, local, name);
		return;
	}
	const own = !!findDraft<LayoutDoc>(w.key)?.dirty;
	const others = otherDrafts(w.key);
	if (!own && !others.length) {
		await renameStep(w, p.id, from, to, name, history.into);
		return;
	}
	// Unsaved changes stay unsaved: the drafts take the rename too, in the same step.
	await history.together(name, () =>
		Promise.all([own ? updateLayout(w, local, name) : null, renameStep(w, p.id, from, to, name, history.into, others)])
	);
}
