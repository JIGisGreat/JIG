/* Folders in the Agents, Prompts and Skills toolbars (docs/library/assets.md#folders): the
   catalogue tree, shown with that kind's resources inside it, as the Chats list shows its folders.
   A folder is a catalogue, so filing something in one files it in the Resource Manager too. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { Catalogue } from '#lib/graph/types.ts';
import { refreshSaved } from '#lib/graph/workflow.svelte.ts';
import { loadAgents } from '#lib/editors/chat/agents.svelte.ts';
import { loadDashboards } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { loadLayouts } from '#lib/editors/layout/layouts.svelte.ts';
import type { ListType } from '#lib/editors/agents/show.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { shows } from '#lib/app/project.svelte.ts';
import { leafName, library } from './library.svelte.ts';
import { allResources, fileResource } from './resources.svelte.ts';

/** A list's folder view, in its area state. */
export interface FolderSpace {
	/** Folders shown open, by catalogue id. */
	open: string[];
	/** The selected folder, while one is selected instead of an item. */
	folder: string | null;
	/** Every folder, not only those holding this kind or nothing. */
	all_folders: boolean;
	/** In a project, what's outside it too (docs/library/projects.md#being-in-a-project). */
	all_projects?: boolean;
}

export interface FolderItem {
	key: string;
	catalogue?: string | null;
}

export type FolderRow =
	| { kind: 'folder'; cat: Catalogue; name: string; depth: number; count: number; has: boolean }
	/** `folder`: the folder it's shown in, where a drop on it files things. */
	| { kind: 'item'; key: string; depth: number; folder: string | null };

const parentOf = (path: string) => path.split('/').slice(0, -1).join('/');

let loading: Promise<unknown> | null = null;

/** Read every kind's list, once, for `usedCatalogues`. Call while setting up, not rendering. */
export function loadEveryKind(): void {
	loading ??= Promise.all([refreshSaved(), loadAgents(), loadDashboards(), loadLayouts()]);
}

/** The catalogues that hold anything, of any kind: a folder holding nothing shows in every list. */
export const usedCatalogues = (): Set<string> => new Set(allResources().flatMap((r) => (r.catalogue ? [r.catalogue] : [])));

/** The rows: folders (each then its folders, then its items, while open) and the items in no
    folder after them; or with `searching`, just the items; in the window's project, only its own
    unless the list's All Projects is on. Walked with a stack, as nesting is
    unlimited. Without `all_folders`, a folder shows if something of this kind is in it, or
    nothing at all is (one just made), or it holds one that does. */
export function folderRows(given: FolderItem[], space: FolderSpace, searching: boolean, used: Set<string> | null): FolderRow[] {
	const items = given.filter((i) => shows(i.key, space.all_projects));
	if (searching) return items.map((i) => ({ kind: 'item', key: i.key, depth: 0, folder: null }));
	const cats = library.catalogues;
	const byPath = new Map(cats.map((c) => [c.path, c]));
	const known = new Map(cats.map((c) => [c.id, c]));

	const held = new Map<string, FolderItem[]>();
	const loose: FolderItem[] = [];
	const count = new Map<string, number>();
	for (const i of items) {
		const cat = i.catalogue ? known.get(i.catalogue) : undefined;
		if (!cat) {
			loose.push(i);
			continue;
		}
		held.set(cat.id, [...(held.get(cat.id) ?? []), i]);
		for (let p = cat.path; p; p = parentOf(p)) {
			const c = byPath.get(p);
			if (c) count.set(c.id, (count.get(c.id) ?? 0) + 1);
		}
	}

	const parents = new Set(cats.map((c) => parentOf(c.path)));
	let shown: Set<string>;
	if (space.all_folders || !used) shown = new Set(cats.map((c) => c.id));
	else {
		shown = new Set();
		for (const c of cats) {
			if (!held.has(c.id) && (used.has(c.id) || parents.has(c.path))) continue;
			for (let p = c.path; p; p = parentOf(p)) {
				const at = byPath.get(p);
				if (at) shown.add(at.id);
			}
		}
	}

	const children = new Map<string, Catalogue[]>();
	for (const c of cats) {
		if (!shown.has(c.id)) continue;
		const parent = parentOf(c.path);
		children.set(parent, [...(children.get(parent) ?? []), c]);
	}
	for (const list of children.values()) list.sort((a, b) => leafName(a.path).localeCompare(leafName(b.path)));

	const out: FolderRow[] = [];
	type Entry = { cat: Catalogue; depth: number } | { items: FolderItem[]; folder: string; depth: number };
	const stack: Entry[] = [...(children.get('') ?? [])].reverse().map((cat) => ({ cat, depth: 0 }));
	while (stack.length) {
		const e = stack.pop()!;
		if ('items' in e) {
			for (const i of e.items) out.push({ kind: 'item', key: i.key, depth: e.depth, folder: e.folder });
			continue;
		}
		const inside = held.get(e.cat.id) ?? [];
		const subs = children.get(e.cat.path) ?? [];
		out.push({ kind: 'folder', cat: e.cat, name: leafName(e.cat.path), depth: e.depth, count: count.get(e.cat.id) ?? 0, has: !!(inside.length || subs.length) });
		if (!space.open.includes(e.cat.id)) continue;
		stack.push({ items: inside, folder: e.cat.id, depth: e.depth + 1 });
		for (const sub of [...subs].reverse()) stack.push({ cat: sub, depth: e.depth + 1 });
	}
	for (const i of loose) out.push({ kind: 'item', key: i.key, depth: 0, folder: null });
	return out;
}

/** The selected folder, while it's still there: where New puts things. */
export const selectedFolder = (space: FolderSpace): string | null =>
	space.folder && library.catalogues.some((c) => c.id === space.folder) ? space.folder : null;

/** The keys of the items shown, in order: what Up and Down move through. */
export const shownKeys = (rows: FolderRow[]): string[] => rows.flatMap((r) => (r.kind === 'item' ? [r.key] : []));

/** Move to Folder, for an item's menu: every folder, indented by depth, and No Folder. */
export function moveToFolder(key: string, current: string | null | undefined): MenuButtonItem {
	const sorted = [...library.catalogues].sort((a, b) => a.path.localeCompare(b.path));
	return {
		id: 'move',
		label: t('Move to Folder'),
		icon: 'lucide:folder-input',
		children: [
			{ id: 'none', label: t('No Folder'), icon: 'lucide:folder-x', checked: !current || !sorted.some((c) => c.id === current), onclick: () => fileResource(key, null) },
			...sorted.map((c, n) => ({
				id: c.id,
				label: `${'    '.repeat(c.path.split('/').length - 1)}${leafName(c.path)}`,
				icon: 'lucide:folder',
				checked: c.id === current,
				separator: n === 0,
				onclick: () => fileResource(key, c.id)
			}))
		]
	};
}

/** What a list's folders say about what it holds, in the language shown. */
export interface FolderWords {
	/** Delete Folder's description. */
	stay: () => string;
	/** Show All Folders' description. */
	others: () => string;
	/** Several dragged: "3 prompts". */
	count: (n: number) => string;
}

export const FOLDER_WORDS: Record<ListType, FolderWords> = {
	agents: {
		stay: () => tip('Folders inside it go too; their agents stay, in no folder'),
		others: () => tip('Also those holding only other kinds, not agents'),
		count: (n) => t(['{n} agent', '{n} agents'], { n })
	},
	skills: {
		stay: () => tip('Folders inside it go too; their skills stay, in no folder'),
		others: () => tip('Also those holding only other kinds, not skills'),
		count: (n) => t(['{n} skill', '{n} skills'], { n })
	},
	prompts: {
		stay: () => tip('Folders inside it go too; their prompts stay, in no folder'),
		others: () => tip('Also those holding only other kinds, not prompts'),
		count: (n) => t(['{n} prompt', '{n} prompts'], { n })
	}
};
