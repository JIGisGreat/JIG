/* The window's project (docs/library/projects.md#being-in-a-project), Blender's scene selector:
   each browser window has its own, kept for the tab in `sessionStorage`, and a new window starts
   in the last one chosen (`localStorage`). Its requests carry it (`x-jig-project`, put into
   `clientHeaders`), so runs started here run in it and what's made here joins it; lists show what
   it points to (`shows`) unless their All Projects is on. The window's active collection is kept
   and sent the same way (`x-jig-collection`); `collections.svelte.ts` has what's done to them. */

import { history } from './undo.svelte.ts';
import { clientHeaders, engineCall, onDataChange } from './engine.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { renameWhenShown } from '#lib/components/DataBlockSelector.svelte';

export interface ProjectInfo {
	key: string;
	id: string;
	type?: 'project' | 'collection';
	name: string;
	/** A collection's: the projects and collections it's in. */
	parents?: string[];
	/** The projects it belongs to: a project's own key, a collection's at the top of its parents. */
	projects?: string[];
	keys: string[];
	paths: string[];
}

/** What a project points to, as `/api/projects/{id}/items` gives it. */
export interface ProjectItem {
	key?: string;
	path?: string;
	kind: string;
	name: string;
	missing?: boolean;
	/** A file that's there: what it is, its size and its time, for its thumbnail. */
	mime?: string;
	size?: number | null;
	modified?: string;
}

export const place = $state<{
	/** The window's project's key; null outside any. */
	project: string | null;
	/** Every project, by name, for the selector and the sidebars' Project fields. */
	projects: ProjectInfo[];
	loaded: boolean;
	/** The window's project's keys, and its workflows' ids (any of their link keys). */
	keys: Set<string>;
	workflows: Set<string>;
	/** Its files and folders, for the File Browser. */
	files: ProjectItem[];
	/** The window's active collection's key, which what's made here joins; null for none. */
	collection: string | null;
	/** Every collection, in any project or none. */
	collections: ProjectInfo[];
}>({ project: null, projects: [], loaded: false, keys: new Set(), workflows: new Set(), files: [], collection: null, collections: [] });

const KEPT = 'jig.project';
const KEPT_COLLECTION = 'jig.collection';

function kept(store: () => Storage, name = KEPT): string | null {
	try {
		return store().getItem(name);
	} catch {
		return null;
	}
}

function keep(key: string | null, name = KEPT): void {
	for (const store of [() => sessionStorage, () => localStorage]) {
		try {
			if (key) store().setItem(name, key);
			else store().removeItem(name);
		} catch {
			// Storage refused (a private window): the project lasts until the page is left.
		}
	}
}

/** The window's project's record. */
export const windowProject = (): ProjectInfo | undefined => place.projects.find((p) => p.key === place.project);

/** The project `key` names, by its name; '' when there's none. */
export const projectName = (key: string | null | undefined): string => place.projects.find((p) => p.key === key)?.name ?? '';

function point(p: ProjectInfo | undefined): void {
	const keys = p?.keys ?? [];
	place.keys = new Set(keys);
	place.workflows = new Set(keys.filter((k) => k.startsWith('lib:')).map((k) => k.split(':')[1]));
}

async function loadFiles(): Promise<void> {
	const p = windowProject();
	if (!p?.paths.length) {
		place.files = [];
		return;
	}
	const got = await engineCall<{ items: ProjectItem[] }>('GET', `/api/projects/${p.id}/items?kind=files`, undefined, { quiet: true });
	if (place.project === p.key) place.files = (got?.items ?? []).filter((i) => i.path);
}

/** Whether a collection is in the window's place: its project's, or in none outside one. */
export const isHere = (c: ProjectInfo): boolean => (place.project ? !!c.projects?.includes(place.project) : !c.projects?.length);

/** The window's active collection's record, while it's in the window's place. */
export const activeCollection = (): ProjectInfo | undefined => place.collections.find((c) => c.key === place.collection && isHere(c));

let loading: Promise<void> | null = null;
let again = false;

/** Read the projects and collections again, and what the window's project points to. Asked while
    reading (a run making many things), it reads once more after, not once per ask. */
export async function loadProjects(): Promise<void> {
	if (loading) {
		again = true;
		return loading;
	}
	loading = (async () => {
		do {
			again = false;
			await readProjects();
		} while (again);
	})().finally(() => (loading = null));
	return loading;
}

async function readProjects(): Promise<void> {
	const list = (kind: string) => engineCall<{ projects: ProjectInfo[] }>('GET', `/api/projects?kind=${kind}`, undefined, { quiet: true });
	const [got, bins] = await Promise.all([list('project'), list('collection')]);
	if (!got || !bins) return;
	place.projects = got.projects;
	place.collections = bins.projects;
	place.loaded = true;
	// A project that's gone: the window is in none; a collection gone, or not here, isn't active.
	if (place.project && !windowProject()) setProject(null);
	if (place.collection && !activeCollection()) setCollection(null);
	point(windowProject());
	await loadFiles();
}

/** Make `key`'s collection the window's active one, which what's made here joins, as a new
    object joins Blender's active collection; null for none. */
export function setCollection(key: string | null): void {
	place.collection = key;
	keep(key, KEPT_COLLECTION);
	if (key) clientHeaders['x-jig-collection'] = key;
	else delete clientHeaders['x-jig-collection'];
}

/** Put the window in `key`'s project, or in none with null. */
export function setProject(key: string | null): void {
	if (key !== place.project) setCollection(null);
	place.project = key;
	keep(key);
	if (key) clientHeaders['x-jig-project'] = key;
	else delete clientHeaders['x-jig-project'];
	point(windowProject());
	void loadFiles();
}

/** Whether a list shows the resource `key` (a workflow by any of its link keys): everything
    outside a project, or with `all` (the list's All Projects); otherwise what the project has. */
export function shows(key: string, all = false): boolean {
	if (all || !place.project) return true;
	if (key.startsWith('lib:')) return place.workflows.has(key.split(':')[1]);
	return place.keys.has(key);
}

/** Make a project and put the window in it, its name selected in the top bar's selector to type
    over; undoing deletes it. The engine numbers a name that's taken ("Project.001"). */
export async function newProject(): Promise<void> {
	const made = await engineCall<ProjectInfo>('POST', '/api/projects', { name: newName('Project') });
	if (!made) return;
	place.projects = [...place.projects, made];
	renameWhenShown(t('Projects'), place.projects.find((p) => p.key === place.project)?.name ?? '');
	setProject(made.key);
	history.push({
		name: t('New Project'),
		undo: async () => void (await engineCall('DELETE', `/api/projects/${made.id}`)),
		redo: async () => void (await engineCall('POST', '/api/projects', { id: made.id, name: made.name }))
	});
}

/** Rename a project or a collection, an undo step once the engine has taken it. */
export async function renameProject(p: ProjectInfo, name: string, step = t('Rename Project')): Promise<void> {
	const before = p.name;
	if (!name.trim() || name === before) return;
	const rename = async (to: string) => void (await engineCall('PATCH', `/api/projects/${p.id}`, { name: to }));
	if (!(await engineCall('PATCH', `/api/projects/${p.id}`, { name }))) return;
	history.push({ name: step, undo: () => rename(before), redo: () => rename(name) });
}

interface Deleted {
	deleted: Record<string, unknown>[];
	unlinked: { key: string; parents: string[] }[];
}

/** Delete a project or a collection: what it points to stays; the collections in it are unlinked,
    and deleted where it was their last parent. Undoing makes each again with its pointers and
    links them again; a project's settings aren't brought back. */
export async function deleteProject(p: ProjectInfo, name = t('Delete Project')): Promise<void> {
	let done = await engineCall<Deleted>('DELETE', `/api/projects/${p.id}`);
	if (!done) return;
	history.push({
		name,
		deletes: true,
		undo: async () => {
			if (!done) return;
			for (const d of done.deleted) await engineCall('POST', '/api/projects', d);
			for (const u of done.unlinked) await engineCall('PATCH', `/api/projects/${u.key.split(':')[1]}`, { parents: u.parents });
		},
		redo: async () => void (done = (await engineCall<Deleted>('DELETE', `/api/projects/${p.id}`)) ?? done)
	});
}

/** Start in the tab's project, or a new tab in the last one chosen. */
export function startProjects(): void {
	const start = kept(() => sessionStorage) ?? kept(() => localStorage);
	if (start) setProject(start);
	// Checked once the collections are read.
	const active = kept(() => sessionStorage, KEPT_COLLECTION) ?? kept(() => localStorage, KEPT_COLLECTION);
	if (active) setCollection(active);
	void loadProjects();
}

onDataChange((c) => {
	if (c.what === 'projects' || c.what === '*') void loadProjects();
});
