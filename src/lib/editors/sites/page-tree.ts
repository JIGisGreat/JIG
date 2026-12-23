/* The Pages list as a tree (docs/editors/sites/list-and-sidebar.md#the-tree): each Page's row under
   its parent Page's, as the Outliner nests what's inside, flattened into the rows shown so the list
   stays one drawn only where it's in view. Walked with a stack, never recursion: a site's Pages
   nest to any depth. Without the page, so `npm run test:editor` runs it (./page-tree.test.ts). */

import type { SiteRow } from './site-rows.ts';

/** The rows shown, in order, and for each its depth and whether it has rows under it. */
export interface PageTree {
	rows: SiteRow[];
	depth: Map<string, number>;
	/** The rows with rows under them, by key. */
	kids: Set<string>;
	/** Under each row with any, its rows' keys, every one, shown or folded. */
	under: Map<string, string[]>;
	/** Each Page's row's parent row, by key; '' for one at the top. */
	parent: Map<string, string>;
}

/** A Page's row is its parent's child; a post, a tag or index page and a redirect are never. */
const isPage = (r: SiteRow) => r.kind === 'page';

/** The rows as a tree: `rows` the list's, sorted as it's sorted (siblings keep that order), each
    Page's under its parent Page's row (`parents`, by layout key; a Page published at two addresses
    is a parent at the first); a row's children hidden while it's in `folded` (by layout key).
    With `shown`, the rows a search matched: those and every row above them, unfolded, so a match
    is seen where it is. A row whose parent isn't in the list is at the top, and so is one in a loop
    that came some other way, so none is lost. */
export function pageTree(rows: SiteRow[], parents: Record<string, string>, folded: Set<string>, shown?: Set<string>): PageTree {
	const row_of = new Map<string, SiteRow>();
	for (const r of rows) if (isPage(r) && !row_of.has(r.layout)) row_of.set(r.layout, r);
	const parent_row = (r: SiteRow): SiteRow | undefined => {
		if (!isPage(r) || row_of.get(r.layout) !== r) return undefined;
		const up = parents[r.layout];
		const p = up ? row_of.get(up) : undefined;
		return p && p !== r ? p : undefined;
	};
	const children = new Map<string, SiteRow[]>();
	const tops: SiteRow[] = [];
	const parent = new Map<string, string>();
	for (const r of rows) {
		const p = parent_row(r);
		if (isPage(r)) parent.set(r.key, p?.key ?? '');
		if (p) {
			const list = children.get(p.key);
			if (list) list.push(r);
			else children.set(p.key, [r]);
		} else tops.push(r);
	}
	// With a search, what's kept: each match and the rows above it.
	let keep: Set<string> | undefined;
	if (shown) {
		keep = new Set();
		for (const r of rows) {
			if (!shown.has(r.key)) continue;
			const seen = new Set<string>();
			for (let at: SiteRow | undefined = r; at && !seen.has(at.key); at = parent_row(at)) {
				seen.add(at.key);
				keep.add(at.key);
			}
		}
	}
	const out: SiteRow[] = [];
	const depth = new Map<string, number>();
	const kids = new Set<string>();
	const under = new Map<string, string[]>();
	for (const [k, list] of children) under.set(k, list.map((r) => r.key));
	const placed = new Set<string>();
	const walk = (from: SiteRow[]) => {
		const stack: [SiteRow, number][] = from.map((r): [SiteRow, number] => [r, 0]).reverse();
		while (stack.length) {
			const [r, d] = stack.pop()!;
			if (placed.has(r.key) || (keep && !keep.has(r.key))) continue;
			placed.add(r.key);
			out.push(r);
			depth.set(r.key, d);
			const below = (children.get(r.key) ?? []).filter((c) => !keep || keep.has(c.key));
			if (!below.length) continue;
			kids.add(r.key);
			if (!keep && folded.has(r.layout)) continue;
			for (let i = below.length - 1; i >= 0; i--) stack.push([below[i], d + 1]);
		}
	};
	// A loop that came some other way has no top: its first row is put at the top, so none is lost.
	const reached = new Set<string>();
	const stack = [...tops];
	while (stack.length) {
		const r = stack.pop()!;
		if (reached.has(r.key)) continue;
		reached.add(r.key);
		stack.push(...(children.get(r.key) ?? []));
	}
	for (const r of rows) {
		if (reached.has(r.key)) continue;
		tops.push(r);
		const more = [r];
		while (more.length) {
			const x = more.pop()!;
			if (reached.has(x.key)) continue;
			reached.add(x.key);
			more.push(...(children.get(x.key) ?? []));
		}
	}
	walk(tops);
	return { rows: out, depth, kids, under, parent };
}

/** Every row under `key`, walked with a stack: Shift+click folds or unfolds a whole branch. */
export function branch(tree: PageTree, key: string): string[] {
	const out: string[] = [];
	const stack = [...(tree.under.get(key) ?? [])];
	const seen = new Set<string>([key]);
	while (stack.length) {
		const k = stack.pop()!;
		if (seen.has(k)) continue;
		seen.add(k);
		out.push(k);
		stack.push(...(tree.under.get(k) ?? []));
	}
	return out;
}

/** The Pages a Page can be put under (`parents` by layout key): every other Page of the site but
    those under it, which would make a loop, each once, by address. */
export function parentChoices(rows: SiteRow[], parents: Record<string, string>, layout: string): SiteRow[] {
	const children = new Map<string, string[]>();
	for (const [child, parent] of Object.entries(parents)) children.set(parent, [...(children.get(parent) ?? []), child]);
	const below = new Set<string>();
	const stack = [layout];
	while (stack.length) {
		const k = stack.pop()!;
		if (below.has(k)) continue;
		below.add(k);
		stack.push(...(children.get(k) ?? []));
	}
	const seen = new Set<string>();
	const out = rows.filter((r) => r.kind === 'page' && !below.has(r.layout) && !seen.has(r.layout) && !!seen.add(r.layout));
	return out.sort((a, b) => a.address.localeCompare(b.address));
}

/** The Orders that put `moving` just before (or `after`) `target`, a row of the same parent, in
    `siblings`, their rows in the order they're listed: each numbered from 1 in its new place
    (docs/library/sites/a-site.md#order), by layout key, only those that change (`order`, what each
    has now). None when it's where it would go, or the two aren't siblings. */
export function reordered(siblings: SiteRow[], moving: SiteRow, target: SiteRow, after: boolean, order: Record<string, number>): Record<string, number> {
	if (moving.key === target.key || !siblings.includes(moving) || !siblings.includes(target)) return {};
	const rest = siblings.filter((r) => r !== moving);
	rest.splice(rest.indexOf(target) + (after ? 1 : 0), 0, moving);
	const out: Record<string, number> = {};
	rest.forEach((r, i) => {
		if ((order[r.layout] ?? 0) !== i + 1) out[r.layout] = i + 1;
	});
	return siblings.every((r, i) => rest[i] === r) ? {} : out;
}
