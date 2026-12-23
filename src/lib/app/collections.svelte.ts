/* Collections (docs/library/projects.md#collections), as Blender's: made in the window's project
   or in none, nested, linked into several projects and collections, and what's in them added and
   removed. Each change is an undo step. Their records and the window's active collection are
   `project.svelte.ts`'s `place`. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { engineCall } from './engine.svelte.ts';
import { history } from './undo.svelte.ts';
import { deleteProject, isHere, place, renameProject, setCollection, windowProject, type ProjectInfo } from './project.svelte.ts';

/** A collection's row in a tree: `path` is the ids from the top, unique where a collection
    linked into two places shows twice, and `parent` the key of the row it's under. Outside any
    project the tree has every collection, under a row for each project (`c` a project's record)
    and then those in none, as the Outliner's Blender File view shows every collection. */
export interface CollectionRow {
	c: ProjectInfo;
	depth: number;
	path: string;
	parent: string | null;
	has_children: boolean;
}

/** What's in each record, by its key, '' for the collections in no project. */
function inside(): Map<string, ProjectInfo[]> {
	const out = new Map<string, ProjectInfo[]>();
	for (const c of place.collections) {
		const ups = c.parents?.length ? c.parents : [''];
		for (const up of ups) out.set(up, [...(out.get(up) ?? []), c]);
	}
	for (const list of out.values()) list.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
	return out;
}

/** The window's project's collections as a tree, or outside one every collection, those inside a
    row shown when its path is in `expanded` (every one with `all`), with an explicit stack. */
export function collectionRows(expanded: string[] | 'all'): CollectionRow[] {
	const kids = inside();
	const top = place.project ?? '';
	const out: CollectionRow[] = [];
	const roots = place.project ? (kids.get(top) ?? []) : [...place.projects, ...(kids.get('') ?? [])];
	const stack: { c: ProjectInfo; depth: number; path: string; parent: string | null; seen: Set<string> }[] =
		[...roots].reverse().map((c) => ({ c, depth: 0, path: c.id, parent: top || null, seen: new Set([c.id]) }));
	while (stack.length) {
		const at = stack.pop()!;
		const children = (kids.get(at.c.key) ?? []).filter((c) => !at.seen.has(c.id));
		out.push({ c: at.c, depth: at.depth, path: at.path, parent: at.parent, has_children: children.length > 0 });
		if (expanded !== 'all' && !expanded.includes(at.path)) continue;
		for (const c of [...children].reverse()) stack.push({ c, depth: at.depth + 1, path: `${at.path}/${c.id}`, parent: at.c.key, seen: new Set([...at.seen, c.id]) });
	}
	return out;
}

/** The record a key names, a project's or a collection's. */
export const record = (key: string): ProjectInfo | undefined => place.projects.find((p) => p.key === key) ?? place.collections.find((c) => c.key === key);

// ── Making and changing ──────────────────────────────────────────────────────

/** A new collection in `parent` (a collection's key), or at the top of the window's project or
    of none; undoing deletes it. */
export async function newCollection(parent: string | null = null): Promise<ProjectInfo | null> {
	const parents = parent ? [parent] : place.project ? [place.project] : [];
	const made = await engineCall<ProjectInfo>('POST', '/api/projects', { type: 'collection', name: newName('Collection'), parents });
	if (!made) return null;
	place.collections = [...place.collections, made];
	history.push({
		name: t('New Collection'),
		undo: async () => void (await engineCall('DELETE', `/api/projects/${made.id}`)),
		redo: async () => void (await engineCall('POST', '/api/projects', { id: made.id, type: 'collection', name: made.name, parents }))
	});
	return made;
}

export const renameCollection = (c: ProjectInfo, name: string) => renameProject(c, name, t('Rename Collection'));

export async function deleteCollection(c: ProjectInfo): Promise<void> {
	if (place.collection === c.key) setCollection(null);
	await deleteProject(c, t('Delete Collection'));
}

async function set_parents(c: ProjectInfo, parents: string[], name: string): Promise<void> {
	const before = c.parents ?? [];
	const put = async (to: string[]) => void (await engineCall('PATCH', `/api/projects/${c.id}`, { parents: to }));
	if (!(await engineCall('PATCH', `/api/projects/${c.id}`, { parents }))) return;
	history.push({ name, undo: () => put(before), redo: () => put(parents) });
}

/** Move a collection from the row it's under into `to`, as dragging does in Blender's Outliner. */
export const moveCollection = (c: ProjectInfo, from: string | null, to: string) =>
	set_parents(c, [...new Set([...(c.parents ?? []).filter((k) => k !== from), to])], t('Move Collection'));

/** Link a collection into another project or collection too, as Ctrl-dragging does. */
export const linkCollection = (c: ProjectInfo, to: string) => set_parents(c, [...new Set([...(c.parents ?? []), to])], t('Link Collection'));

/** Take a collection out of one of its parents; it stays in the others. */
export const unlinkCollection = (c: ProjectInfo, from: string) => set_parents(c, (c.parents ?? []).filter((k) => k !== from), t('Unlink Collection'));

// ── What's in them ───────────────────────────────────────────────────────────

interface Pointers {
	id: string;
	keys: string[];
	paths: string[];
}

const some = (p: Pointers) => p.keys.length + p.paths.length > 0;
const send = (verb: 'add' | 'remove', p: Pointers) =>
	engineCall('POST', `/api/projects/${p.id}/items${verb === 'remove' ? '/remove' : ''}`, { keys: p.keys, paths: p.paths });

/** Add resources' keys and files' paths to a project or collection, and so to every project it's
    in. Undoing takes out of each what this added to it. */
export async function addTo(ref: string, keys: string[], paths: string[]): Promise<void> {
	const target = record(ref);
	if (!target) return;
	const tops = (target.projects ?? []).filter((k) => k !== target.key).flatMap((k) => record(k) ?? []);
	const added = [target, ...tops].map((r) => ({ id: r.id, keys: keys.filter((k) => !r.keys.includes(k)), paths: paths.filter((x) => !r.paths.includes(x)) })).filter(some);
	if (!added.length || !(await send('add', { id: target.id, keys, paths }))) return;
	history.push({
		name: target.type === 'collection' ? t('Add to Collection') : t('Add to Project'),
		undo: async () => void (await Promise.all(added.map((p) => send('remove', p)))),
		redo: async () => void (await send('add', { id: target.id, keys, paths }))
	});
}

/** Take them out of a project or collection, never deleting them: out of a project, out of the
    collections in it too. Undoing puts each back where it was. */
export async function removeFrom(ref: string, keys: string[], paths: string[]): Promise<void> {
	const target = record(ref);
	if (!target) return;
	const within = target.type === 'collection' ? [target] : [target, ...place.collections.filter((c) => c.projects?.includes(target.key))];
	const had = within.map((r) => ({ id: r.id, keys: keys.filter((k) => r.keys.includes(k)), paths: paths.filter((x) => r.paths.includes(x)) })).filter(some);
	if (!had.length || !(await send('remove', { id: target.id, keys, paths }))) return;
	history.push({
		name: target.type === 'collection' ? t('Remove from Collection') : t('Remove from Project'),
		undo: async () => void (await Promise.all(had.map((p) => send('add', p)))),
		redo: async () => void (await send('remove', { id: target.id, keys, paths }))
	});
}

/** Whether a record has every one of them already. */
const holds = (r: ProjectInfo, keys: string[], paths: string[]) => keys.every((k) => r.keys.includes(k)) && paths.every((x) => r.paths.includes(x));

/** Add To's submenu, for a right-click on resources or files: the window's project and its
    collections, or outside one each project and the collections in none. */
export function addToItems(keys: string[], paths: string[]): MenuButtonItem[] {
	const p = windowProject();
	const item = (r: ProjectInfo, label: string, icon: string, separator = false): MenuButtonItem => {
		const there = holds(r, keys, paths);
		return { id: r.key, label, icon, separator, disabled: there, description: there ? tip('In it already') : undefined, onclick: () => void addTo(r.key, keys, paths) };
	};
	// Outside a project the rows have every project, its collections under it.
	const names = new Map<string, string>();
	const rows = collectionRows('all').map((row, i) => {
		const label = row.parent && names.has(row.parent) ? `${names.get(row.parent)} / ${row.c.name}` : row.c.name;
		names.set(row.c.key, label);
		return item(row.c, label, row.c.type === 'project' ? 'lucide:folder-kanban' : 'lucide:box', !!p && i === 0);
	});
	const out = [...(p ? [item(p, p.name, 'lucide:folder-kanban')] : []), ...rows];
	return out.length ? out : [{ id: 'none', label: t('No projects or collections yet'), disabled: true }];
}

/** Remove From: the collection shown, then the window's project, those that have any of them. */
export function removeItems(keys: string[], paths: string[], shown: ProjectInfo | undefined): MenuButtonItem[] {
	const has = (r: ProjectInfo) => keys.some((k) => r.keys.includes(k)) || paths.some((x) => r.paths.includes(x));
	const out: MenuButtonItem[] = [];
	if (shown && has(shown)) out.push({ id: 'remove-collection', label: t('Remove from Collection'), icon: 'lucide:box', description: tip('From “{name}”; it stays in the project', { name: shown.name }), onclick: () => void removeFrom(shown.key, keys, paths) });
	const p = windowProject();
	if (p && has(p)) out.push({ id: 'remove-project', label: t('Remove from Project'), icon: 'lucide:folder-minus', description: tip('From “{name}” and its collections; nothing is deleted', { name: p.name }), onclick: () => void removeFrom(p.key, keys, paths) });
	return out;
}

/** What a right-click on resources or files offers for collections: Add To, and Remove From. */
export const collectionItems = (keys: string[], paths: string[], shown?: ProjectInfo): MenuButtonItem[] => [
	{ id: 'add-to', label: t('Add to'), icon: 'lucide:box', separator: true, children: addToItems(keys, paths) },
	...removeItems(keys, paths, shown)
];

/** The collections the Resource Manager can show: the window's project's, or every one outside
    a project. */
export const collectionsShown = (): ProjectInfo[] => (place.project ? place.collections.filter(isHere) : place.collections);
