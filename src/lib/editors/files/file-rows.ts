/* What a File Browser shows: each folder's entries filtered and sorted, and in the Tree display the
   open folders' entries under them, walked with a stack. */

import { matches } from '#lib/utils/search.ts';
import type { Browser, Row, Sort } from './browser.svelte.ts';
import { parent, type FileEntry } from './files.svelte.ts';

/** Names compared as people read them, numbers as numbers and without case or accents: one
    collator for every comparison, since `localeCompare` with options makes one each time (sorting
    200,000 names took seconds). */
const names = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

/** The entries one folder shows, filtered and sorted. In the tree, a folder holding a match
    to the search shows too. */
function arrange(b: Browser, list: FileEntry[], holding: Set<string>): FileEntry[] {
	const { dialog, space } = b;
	const exts = dialog?.extensions;
	const accept = dialog?.accept;
	const kept = list.filter((e) => {
		if (space.show === 'files' && e.kind === 'folder') return false;
		if (dialog?.mode === 'folder' && e.kind !== 'folder') return false;
		if (exts && e.kind !== 'folder' && !exts.some((x) => e.name.toLowerCase().endsWith(x))) return false;
		if (accept && e.kind !== 'folder' && !accept(e)) return false;
		if (space.show === 'folders' && e.kind !== 'folder') return false;
		return matches(space.query, e.name) || holding.has(e.path);
	});
	const dir = b.view.reverse ? -1 : 1;
	const by: Record<Sort, (a: FileEntry, b: FileEntry) => number> = {
		name: (a, b) => names.compare(a.name, b.name),
		modified: (a, b) => a.modified.localeCompare(b.modified),
		size: (a, b) => (a.size ?? 0) - (b.size ?? 0),
		type: (a, b) => a.extension.localeCompare(b.extension) || by.name(a, b)
	};
	const sort = b.sort;
	// Folders first, as Blender sorts.
	return kept.sort((a, b) => (a.kind === 'folder' ? 0 : 1) - (b.kind === 'folder' ? 0 : 1) || dir * by[sort](a, b));
}

/** The rows, with how deep each is in the tree (0 outside it). `made` is the rows made last, so a
    row that's the same is the same object and isn't drawn again: opening a folder draws what's in
    it, not every row (30 folders open, 140 ms a click). */
export function fileRows(b: Browser, made: Map<string, Row>): { rows: Row[]; made: Map<string, Row> } {
	const next = new Map<string, Row>();
	const row_for = (entry: FileEntry, depth: number): Row => {
		const had = made.get(entry.path);
		const row = had && had.entry === entry && had.depth === depth ? had : { entry, depth };
		next.set(entry.path, row);
		return row;
	};
	const { folder, space } = b;
	if (!b.tree || !folder) return { rows: arrange(b, b.entries, new Set()).map((entry) => row_for(entry, 0)), made: next };
	// The open folders holding a match to the search.
	const holding = new Set<string>();
	if (space.query.trim()) {
		for (const list of b.inside.values()) {
			for (const e of list) {
				if (!matches(space.query, e.name)) continue;
				for (let p = parent(e.path); p && p !== folder.path && !holding.has(p); p = parent(p)) holding.add(p);
			}
		}
	}
	const rows: Row[] = [];
	const stack = arrange(b, b.entries, holding).reverse().map((entry) => row_for(entry, 0));
	while (stack.length) {
		const row = stack.pop()!;
		rows.push(row);
		const held = b.is_open(row.entry.path) && b.inside.get(row.entry.path);
		if (held) stack.push(...arrange(b, held, holding).reverse().map((entry) => row_for(entry, row.depth + 1)));
	}
	return { rows, made: next };
}
