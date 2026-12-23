/* Joining areas, Blender's corner drag out of an area (../layout.svelte.ts): planned from the
   areas' rectangles, trimming the longer one to fit, then cut back into splits. */

import type { AreaLeaf, AreaSplit, AreaTree, TreeHolder, Workspace } from '../layout.svelte.ts';
import { areas, locate } from './store.svelte.ts';
import { copyOf, nodes, replace, split } from './tree.svelte.ts';

export interface Rect {
	x0: number;
	y0: number;
	x1: number;
	y1: number;
}

const EPS = 1e-4;
const near = (a: number, b: number) => Math.abs(a - b) < EPS;

/** Every area under `root`, with its rectangle as a share of the root's (0–1). */
export function rects(root: AreaTree): { leaf: AreaLeaf; rect: Rect }[] {
	const out: { leaf: AreaLeaf; rect: Rect }[] = [];
	const stack: { node: AreaTree; rect: Rect }[] = [{ node: root, rect: { x0: 0, y0: 0, x1: 1, y1: 1 } }];
	while (stack.length) {
		const { node, rect } = stack.pop()!;
		if (node.kind === 'area') {
			out.push({ leaf: node, rect });
			continue;
		}
		const { x0, y0, x1, y1 } = rect;
		if (node.dir === 'row') {
			const c = x0 + (x1 - x0) * node.ratio;
			stack.push({ node: node.a, rect: { x0, y0, x1: c, y1 } }, { node: node.b, rect: { x0: c, y0, x1, y1 } });
		} else {
			const c = y0 + (y1 - y0) * node.ratio;
			stack.push({ node: node.a, rect: { x0, y0, x1, y1: c } }, { node: node.b, rect: { x0, y0: c, x1, y1 } });
		}
	}
	return out;
}

/** A split tree for areas that tile `region` exactly, cutting along lines no area crosses;
    null if they can't be cut that way. `prefer` is tried first. */
function tile(items: { leaf: AreaLeaf; rect: Rect }[], region: Rect, prefer: AreaSplit['dir']): AreaTree | null {
	let result: AreaTree | null = null;
	let failed = false;
	const stack: { items: typeof items; region: Rect; put: (t: AreaTree) => void }[] = [
		{ items, region, put: (t) => (result = t) }
	];
	while (stack.length && !failed) {
		const job = stack.pop()!;
		if (job.items.length === 1) {
			job.put(job.items[0].leaf);
			continue;
		}
		const cut = findCut(job.items, job.region, prefer) ?? findCut(job.items, job.region, prefer === 'row' ? 'column' : 'row');
		if (!cut) {
			failed = true;
			break;
		}
		const { dir, at } = cut;
		const row = dir === 'row';
		const lo = row ? job.region.x0 : job.region.y0;
		const hi = row ? job.region.x1 : job.region.y1;
		const node = split(dir, (at - lo) / (hi - lo), job.items[0].leaf, job.items[0].leaf);
		job.put(node);
		const first = job.items.filter((i) => (row ? i.rect.x1 : i.rect.y1) <= at + EPS);
		const second = job.items.filter((i) => !first.includes(i));
		const ra = row ? { ...job.region, x1: at } : { ...job.region, y1: at };
		const rb = row ? { ...job.region, x0: at } : { ...job.region, y0: at };
		stack.push({ items: first, region: ra, put: (t) => { node.a = t; } }, { items: second, region: rb, put: (t) => { node.b = t; } });
	}
	return failed ? null : result;
}

/** A line across `region` in direction `dir` that no area crosses. */
function findCut(items: { rect: Rect }[], region: Rect, dir: AreaSplit['dir']): { dir: AreaSplit['dir']; at: number } | null {
	const row = dir === 'row';
	const end = row ? region.x1 : region.y1;
	const candidates = [...new Set(items.map((i) => (row ? i.rect.x1 : i.rect.y1)))].sort((a, b) => a - b);
	for (const at of candidates) {
		if (near(at, end)) continue;
		const crossed = items.some((i) => {
			const [a, b] = row ? [i.rect.x0, i.rect.x1] : [i.rect.y0, i.rect.y1];
			return a < at - EPS && b > at + EPS;
		});
		if (!crossed) return { dir, at };
	}
	return null;
}

/** The smallest subtree holding both areas, and its parent. */
function common(holder: TreeHolder, a: string, b: string): { node: AreaTree; parent: AreaSplit | null } | null {
	const chain = (id: string) => {
		const parents = new Map<string, { node: AreaTree; parent: AreaSplit | null }>();
		for (const item of nodes(holder.root)) parents.set(item.node.id, item);
		const out: { node: AreaTree; parent: AreaSplit | null }[] = [];
		for (let at = parents.get(id); at; at = at.parent ? parents.get(at.parent.id) : undefined) out.push(at);
		return out;
	};
	const ca = chain(a);
	const ids = new Set(chain(b).map((c) => c.node.id));
	return ca.find((c) => ids.has(c.node.id)) ?? null;
}

/** How far apart (as a share of the workspace's width and height) two areas' edges may be
    and still join; the edges are snapped together first, as in Blender. */
export interface JoinTolerance {
	x: number;
	y: number;
}

/** Move every edge at `from` to `to` along one axis. Null if an area would vanish. */
function snapEdge(items: { leaf: AreaLeaf; rect: Rect }[], axis: 'x' | 'y', from: number, to: number): typeof items | null {
	const [k0, k1] = axis === 'x' ? (['x0', 'x1'] as const) : (['y0', 'y1'] as const);
	const out = items.map((i) => {
		const rect = { ...i.rect };
		if (near(rect[k0], from)) rect[k0] = to;
		if (near(rect[k1], from)) rect[k1] = to;
		return { leaf: i.leaf, rect };
	});
	return out.every((i) => i.rect[k1] - i.rect[k0] > EPS) ? out : null;
}

type Placed = { leaf: AreaLeaf; rect: Rect };

const bounds = (items: Placed[]): Rect => ({
	x0: Math.min(...items.map((i) => i.rect.x0)),
	y0: Math.min(...items.map((i) => i.rect.y0)),
	x1: Math.max(...items.map((i) => i.rect.x1)),
	y1: Math.max(...items.map((i) => i.rect.y1))
});

const union = (a: Rect, b: Rect): Rect => ({ x0: Math.min(a.x0, b.x0), y0: Math.min(a.y0, b.y0), x1: Math.max(a.x1, b.x1), y1: Math.max(a.y1, b.y1) });

/** Whether `a` and `b` share a whole edge, so their union is a rectangle. */
function wholeEdge(a: Rect, b: Rect): boolean {
	const spanX = near(a.x0, b.x0) && near(a.x1, b.x1);
	const spanY = near(a.y0, b.y0) && near(a.y1, b.y1);
	return (spanY && (near(a.x1, b.x0) || near(a.x0, b.x1))) || (spanX && (near(a.y1, b.y0) || near(a.y0, b.y1)));
}

/** `inner` as a share of `outer`, for drawing it inside the area's box. */
const within = (inner: Rect, outer: Rect): Rect => {
	const w = outer.x1 - outer.x0;
	const h = outer.y1 - outer.y0;
	const share = (v: number) => Math.min(1, Math.max(0, v));
	return {
		x0: share((inner.x0 - outer.x0) / w),
		y0: share((inner.y0 - outer.y0) / h),
		x1: share((inner.x1 - outer.x0) / w),
		y1: share((inner.y1 - outer.y0) / h)
	};
};

/** What a join takes: the part of the area dragged from that grows and the part of the
    neighbour it takes over, each as a share of that area's own rectangle. */
export interface JoinShape {
	keep: Rect;
	take: Rect;
}

/** How `keep` would take over `remove`, as Blender's `screen_area_join_ex` does it: the
    subtree to replace and its new shape. The two must touch along part of an edge. Ends
    up to `tol` apart are snapped together; past that, the longer area is trimmed to the
    other's length first. What's trimmed off the neighbour stays, an area of its own; what's
    trimmed off the area dragged from is closed, along with any of the neighbour's, by an
    area beside it that shares its whole edge (where none does, it stays too). */
function planJoin(
	keep: string,
	remove: string,
	tol: JoinTolerance = { x: 0, y: 0 }
): { ws: Workspace; holder: TreeHolder; at: { node: AreaTree; parent: AreaSplit | null }; tree: AreaTree; shape: JoinShape } | null {
	const found = locate(keep);
	if (!found || found.node.kind !== 'area' || keep === remove || found.ws.home) return null;
	const { ws, holder } = found;
	if (!areas(holder.root).some((l) => l.id === remove)) return null;
	let at = common(holder, keep, remove);
	if (!at || at.node.kind !== 'split') return null;

	// Rectangles in the workspace's terms (so the tolerance applies), for the areas under
	// the common subtree, whose rectangle is the region the edges snap within.
	const all = rects(holder.root);
	const under = new Set(areas(at.node).map((l) => l.id));
	let items = all.filter((i) => under.has(i.leaf.id));
	const region = bounds(items);
	const get = (id: string) => items.find((i) => i.leaf.id === id)!.rect;
	let k = get(keep);
	let r = get(remove);
	const from = { ...k };
	const to = { ...r };

	// Which edge they touch along: the axis their ends lie on, which must overlap by at
	// least the tolerance (or the shorter area's whole length), as in Blender.
	const touch = (a: number, b: number) => Math.abs(a - b) <= EPS;
	const overlap = (axis: 'x' | 'y') => {
		const [lo, hi] = axis === 'y' ? (['y0', 'y1'] as const) : (['x0', 'x1'] as const);
		const least = Math.max(EPS, Math.min(tol[axis], k[hi] - k[lo], r[hi] - r[lo]) - EPS);
		return Math.min(k[hi], r[hi]) - Math.max(k[lo], r[lo]) >= least;
	};
	const side_by_side = (touch(k.x1, r.x0) || touch(k.x0, r.x1)) && overlap('y');
	const stacked = (touch(k.y1, r.y0) || touch(k.y0, r.y1)) && overlap('x');
	if (!side_by_side && !stacked) return null;
	const axis = side_by_side ? 'y' : 'x';
	const ends = axis === 'y' ? (['y0', 'y1'] as const) : (['x0', 'x1'] as const);

	// Line up ends within the tolerance: the target's move to the source's, unless the
	// target's is on the region's boundary, which can't move.
	for (const end of ends) {
		if (near(k[end], r[end]) || Math.abs(k[end] - r[end]) > tol[axis] + EPS) continue;
		const fixed = near(r[end], region[end]);
		const snapped = fixed ? snapEdge(items, axis, k[end], r[end]) : snapEdge(items, axis, r[end], k[end]);
		if (!snapped) return null;
		items = snapped;
		k = get(keep);
		r = get(remove);
	}

	// Trim the longer one at each end that's still out of line.
	const kept: Placed[] = [];
	const closed: Placed[] = [];
	for (const end of ends) {
		const outward = end === ends[0] ? -1 : 1;
		const over = (r[end] - k[end]) * outward;
		if (over <= EPS) {
			if (over < -EPS) closed.push(trim(items, keep, end, r[end]));
			continue;
		}
		kept.push(trim(items, remove, end, k[end]));
	}
	k = get(keep);
	r = get(remove);
	const shape = { keep: within(k, from), take: within(r, to) };
	if (closed.length) closed.push(...kept.splice(0));

	// The rest of the workspace, with the area dragged from grown over the neighbour.
	let world: Placed[] = [
		...all.filter((i) => !under.has(i.leaf.id)),
		...items.filter((i) => i.leaf.id !== remove).map((i) => (i.leaf.id === keep ? { leaf: i.leaf, rect: union(k, r) } : i)),
		...kept
	];
	for (const piece of closed) {
		const by = world.find((i) => i.leaf.id !== keep && wholeEdge(i.rect, piece.rect));
		if (!by) {
			world.push(piece);
			continue;
		}
		world = world.map((i) => (i === by ? { leaf: i.leaf, rect: union(i.rect, piece.rect) } : i));
		at = common(holder, at.node.id, by.leaf.id) ?? at;
	}

	const inside = new Set(areas(at.node).map((l) => l.id));
	const pieces = new Set([...kept, ...closed].map((i) => i.leaf.id));
	const rest = world
		.filter((i) => inside.has(i.leaf.id) || pieces.has(i.leaf.id))
		.map((i) => ({ leaf: pieces.has(i.leaf.id) ? i.leaf : ($state.snapshot(i.leaf) as AreaLeaf), rect: i.rect }));
	const tree = at.node.kind === 'split' ? tile(rest, bounds(rest), at.node.dir) : null;
	return tree ? { ws, holder, at, tree, shape } : null;
}

/** Cut area `id` back to `to` at its `end`, and give what's cut off, a copy of the area,
    its own rectangle. */
function trim(items: Placed[], id: string, end: keyof Rect, to: number): Placed {
	const item = items.find((i) => i.leaf.id === id)!;
	const lo = end === 'x0' || end === 'y0';
	const axis = end[0] as 'x' | 'y';
	const piece = { ...item.rect, [lo ? `${axis}1` : `${axis}0`]: to };
	item.rect = { ...item.rect, [end]: to };
	return { leaf: copyOf(item.leaf), rect: piece };
}

/** What `keep` would take of `remove` and keep of itself, or null if they can't join (not
    side by side, or the result is a layout no splits can make). */
export function joinShape(keep: string, remove: string, tol?: JoinTolerance): JoinShape | null {
	return planJoin(keep, remove, tol)?.shape ?? null;
}

/** Blender's join: `keep` grows over `remove` (trimmed to fit), which is closed. */
export function joinAreas(keep: string, remove: string, tol?: JoinTolerance): boolean {
	const plan = planJoin(keep, remove, tol);
	if (!plan) return false;
	plan.ws.maximized = null;
	replace(plan.holder, plan.at.parent, plan.at.node, plan.tree);
	return true;
}
