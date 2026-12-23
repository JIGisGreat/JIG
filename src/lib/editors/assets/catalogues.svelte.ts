/* The asset catalogues (./library.svelte.ts): editing them, each an undo step, and the tree as
   rows. */

import { report } from '#lib/app/engine.svelte.ts';
import { newName, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { askName } from '#lib/app/asking.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import type { Catalogue } from '#lib/graph/types.ts';
import { library, refreshLibrary } from './library.svelte.ts';

// Catalogue editing is an engine operation (docs/architecture/operations/README.md): the engine
// makes parents, picks free names and moves what's inside, so nodes do exactly what the browser
// does.

const parentOf = (path: string) => path.split('/').slice(0, -1).join('/');
export const leafName = (path: string) => path.split('/').pop() ?? path;

/** An error's sentence, given its text; null when undoing or redoing, which the history reports. */
type Failure = ((error: string) => string) | null;

async function catalogueOp(path: string, init: RequestInit, failure: Failure): Promise<Catalogue | null> {
	try {
		const body = await api<{ catalogue?: Catalogue | null; catalogues: Catalogue[] }>(path, init);
		library.catalogues = body.catalogues;
		return body.catalogue ?? null;
	} catch (e) {
		await refreshLibrary();
		// Undo and redo report through the history instead.
		if (failure === null) throw e;
		report('error', failure(e instanceof Error ? e.message : String(e)));
		return null;
	}
}

// Each edit is an undo step whose reverse is another catalogue operation
// (docs/editors/window/saving-and-undo.md#undo). They're quiet when undone or redone: the history
// reports.

const post = (path: string, extra: object = {}, failure: Failure = null) =>
	catalogueOp('/api/catalogues', { method: 'POST', body: JSON.stringify({ path, ...extra }) }, failure);
const patchCatalogue = (id: string, body: object, failure: Failure = null) =>
	catalogueOp(`/api/catalogues/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(body) }, failure);
const remove = (id: string, failure: Failure = null) =>
	catalogueOp(`/api/catalogues/${encodeURIComponent(id)}`, { method: 'DELETE' }, failure);

/** A catalogue just made by a button or a menu outside its tree (the header's New), for the tree
    showing it to start renaming, as one made from the tree's own menu does. */
export const naming = $state<{ catalogue: string | null }>({ catalogue: null });

/** A new catalogue inside `parentId` (or at the top), named `name` ("Catalogue") or the next free
    name ("Catalogue.001"). A `/` in the name makes the catalogues it names too, where they aren't
    there yet: one undo step makes and removes them all. */
export async function addCatalogue(parentId?: string | null, name = newName('Catalogue')): Promise<Catalogue | null> {
	const into = history.into;
	const parent = library.catalogues.find((c) => c.id === parentId)?.path;
	const path = parent ? `${parent}/${name}` : name;
	const before = new Set(library.catalogues.map((c) => c.id));
	const cat = await post(path, { unique: true }, (error) => rpt("Couldn't add a catalogue: {error}", { error }));
	if (cat) {
		// It and the parents made for it, outermost first; undo removes the outermost, and what's in them with them.
		const made = library.catalogues
			.filter((c) => !before.has(c.id) && (c.id === cat.id || cat.path.startsWith(`${c.path}/`)))
			.map((c) => ({ ...c }))
			.sort((a, b) => a.path.split('/').length - b.path.split('/').length);
		if (!made.some((c) => c.id === cat.id)) made.push({ ...cat });
		const outermost = made[0];
		history.push({
			name: t('Add Catalogue'),
			undo: async () => void (await remove(outermost.id)),
			redo: async () => {
				for (const c of made) await post(c.path, { id: c.id });
			}
		}, into);
		// A rename right after (the new row's name field) is part of adding it.
	}
	return cat;
}

/** A Catalogue select's choices (Mark as Asset's fields, the Resource Manager's sidebar):
    Unassigned, the catalogues by path, then New Catalogue…, which `pickCatalogue` asks a name for. */
export const NEW_CATALOGUE = '\u0000new';
export function catalogueChoices(): { value: string; label: string; description?: string }[] {
	return [
		{ value: '', label: t('Unassigned') },
		...[...library.catalogues].sort((a, b) => a.path.localeCompare(b.path)).map((c) => ({ value: c.id, label: c.path.replaceAll('/', ' › ') })),
		{ value: NEW_CATALOGUE, label: t('New Catalogue…'), description: tip('Make one and file it there; a / in the name makes one inside another') }
	];
}

/** File something by a Catalogue select's choice: `file` is given a catalogue's id, null for
    Unassigned, or for New Catalogue… a new one named as asked (nothing if Cancelled), the making
    and the filing one undo step. `file` takes `history.into` before it waits, as `together` asks. */
export async function pickCatalogue(value: string, file: (id: string | null) => unknown): Promise<void> {
	if (value !== NEW_CATALOGUE) return void (await file(value || null));
	const name = await askName({
		title: t('New Catalogue'),
		description: tip('It’s filed in the new catalogue, which the Resource Manager and the Add menu list.'),
		label: t('Make and File'),
		field: { label: t('Name'), value: newName('Catalogue') }
	});
	if (!name) return;
	await history.together(t('New Catalogue'), async () => {
		const into = history.into;
		const made = await addCatalogue(null, name);
		if (made) await history.within(into, () => file(made.id));
	});
}

export function renameCatalogue(id: string, name: string): void {
	const cat = library.catalogues.find((c) => c.id === id);
	const clean = name.replaceAll('/', ' ').trim();
	if (!cat || !clean || clean === leafName(cat.path)) return;
	const old = leafName(cat.path);
	void patchCatalogue(id, { name: clean }, (error) => rpt("Couldn't rename the catalogue: {error}", { error })).then((done) => {
		if (done)
			history.push({
				name: t('Rename Catalogue'),
				undo: async () => void (await patchCatalogue(id, { name: old })),
				redo: async () => void (await patchCatalogue(id, { name: clean }))
			});
	});
}

/** Put a catalogue inside another (or at the top). Not into itself or what's inside it. */
export function moveCatalogue(id: string, intoId: string | null): void {
	const cat = library.catalogues.find((c) => c.id === id);
	const into = intoId ? library.catalogues.find((c) => c.id === intoId)?.path : '';
	if (!cat || into === undefined || into === cat.path || into.startsWith(`${cat.path}/`)) return;
	if (into === parentOf(cat.path)) return;
	const from = library.catalogues.find((c) => c.path === parentOf(cat.path))?.id ?? null;
	void patchCatalogue(id, { parent: intoId }, (error) => rpt("Couldn't move the catalogue: {error}", { error })).then((done) => {
		if (done)
			history.push({
				name: t('Move Catalogue'),
				undo: async () => void (await patchCatalogue(id, { parent: from })),
				redo: async () => void (await patchCatalogue(id, { parent: intoId }))
			});
	});
}

/** Delete a catalogue and those inside it. Their assets become Unassigned, as in Blender; undo
    brings the catalogues back with their ids, so the assets are in them again. */
export function deleteCatalogue(id: string): void {
	const gone = library.catalogues
		.filter((c) => catalogueAndChildren(id).has(c.id))
		.map((c) => ({ ...c }))
		.sort((a, b) => a.path.split('/').length - b.path.split('/').length);
	void remove(id, (error) => rpt("Couldn't delete the catalogue: {error}", { error })).then(() => {
		if (gone.length && !library.catalogues.some((c) => c.id === id))
			history.push({
				name: t('Delete Catalogue'),
				deletes: true,
				undo: async () => {
					for (const c of gone) await post(c.path, { id: c.id });
				},
				redo: async () => void (await remove(id))
			});
	});
}

export function cataloguePath(id: string | null | undefined): string | null {
	return (id && library.catalogues.find((c) => c.id === id)?.path) || null;
}

/** Ids of a catalogue and every catalogue inside it. */
export function catalogueAndChildren(id: string): Set<string> {
	const path = cataloguePath(id);
	return new Set(library.catalogues.filter((c) => path && (c.path === path || c.path.startsWith(`${path}/`))).map((c) => c.id));
}

export interface CatalogueRow {
	cat: Catalogue;
	name: string;
	depth: number;
	hasChildren: boolean;
}

/** The catalogue tree as rows, in path order, skipping what's inside collapsed catalogues. */
export function catalogueRows(expanded: string[]): CatalogueRow[] {
	const open = new Set(expanded);
	const sorted = [...library.catalogues].sort((a, b) => {
		const pa = a.path.split('/');
		const pb = b.path.split('/');
		for (let i = 0; i < Math.min(pa.length, pb.length); i++) {
			const c = pa[i].localeCompare(pb[i]);
			if (c) return c;
		}
		return pa.length - pb.length;
	});
	const byPath = new Map(sorted.map((c) => [c.path, c]));
	const rows: CatalogueRow[] = [];
	for (const cat of sorted) {
		let shown = true;
		for (let p = parentOf(cat.path); p; p = parentOf(p)) {
			const parent = byPath.get(p);
			if (parent && !open.has(parent.id)) shown = false;
		}
		if (!shown) continue;
		rows.push({
			cat,
			name: leafName(cat.path),
			depth: cat.path.split('/').length - 1,
			hasChildren: sorted.some((c) => c.path.startsWith(`${cat.path}/`))
		});
	}
	return rows;
}
