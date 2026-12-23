/* Several components dropped together in the tree (docs/editors/layout-editor/the-editor.md),
   pure over the flat list so it's tested beside it (`place-many.test.ts`). */

import type { LayoutComponent } from './layout-types.ts';
import { walk } from './tree.ts';

/** The selected that aren't inside another selected, in the tree's order: what moves, since what's
    inside one comes with it and keeps its nesting. One walk, so a big selection is quick. */
export function movers(list: LayoutComponent[], ids: Iterable<string>): LayoutComponent[] {
	const chosen = new Set(ids);
	const under = new Set<string>();
	const out: LayoutComponent[] = [];
	// Parents come before their children, so what's inside a mover or a selected one is known.
	for (const { c } of walk(list)) {
		const inside = !!c.parent && under.has(c.parent);
		if (inside || chosen.has(c.id)) under.add(c.id);
		if (!inside && chosen.has(c.id)) out.push(c);
	}
	return out;
}

/** `list` with `ids` (and what's inside them) put into `parent` (a container, or null for the
    widget's own column), together and in the tree's order, before `before` there or last, and the
    ones moved. Null when nothing would move, or `parent` is one moved or inside one (nothing goes
    into itself, or isn't a container, by `holds`). `place` is told of each one moved, to fix what depends on where it is. */
export function placeMany(
	list: LayoutComponent[],
	ids: Iterable<string>,
	parent: string | null,
	before: string | null,
	holds: (c: LayoutComponent) => boolean,
	place?: (list: LayoutComponent[], c: LayoutComponent) => void
): { list: LayoutComponent[]; moved: LayoutComponent[] } | null {
	const moved = movers(list, ids);
	if (!moved.length) return null;
	const into = parent ? list.find((x) => x.id === parent) : undefined;
	if (parent) {
		if (!into || !holds(into)) return null;
		// Parent: moved, or inside one moved.
		const byId = new Map(list.map((c) => [c.id, c]));
		const go = new Set(moved.map((c) => c.id));
		for (let p: string | null = parent, n = 0; p && n <= list.length; p = byId.get(p)?.parent ?? null, n++) if (go.has(p)) return null;
	}
	const was = JSON.stringify(walk(list).map((r) => [r.c.id, r.depth]));
	const go = new Set(moved.map((c) => c.id));
	// What it goes before can't be one that's moving: it goes before the next that stays.
	let stays = before;
	if (stays && go.has(stays)) {
		const here = list.filter((x) => x.parent === parent);
		stays = here.slice(here.findIndex((x) => x.id === before)).find((x) => !go.has(x.id))?.id ?? null;
	}
	const out = list.filter((c) => !go.has(c.id));
	for (const c of moved) {
		c.parent = parent;
		place?.(out, c);
	}
	const at = stays ? out.findIndex((x) => x.id === stays) : -1;
	if (at < 0) out.push(...moved);
	else out.splice(at, 0, ...moved);
	if (JSON.stringify(walk(out).map((r) => [r.c.id, r.depth])) === was) return null;
	return { list: out, moved };
}
