/* A widget's component tree (layouts.svelte.ts), kept flat with `parent`: walked with a stack,
   never recursion. */

import type { LayoutComponent, LayoutPage } from './layouts.svelte.ts';

/** Its components, or a Layout's on all its pages (docs/editors/layout-editor/pages.md#pages): ids
    are unique across them all, so a control or a parent is found by its id wherever it is. A
    Layout's own are only ever its page's shown (`onPage`), so they're left out. */
export function everyComponent(w: { components: LayoutComponent[]; pages?: LayoutPage[] }): LayoutComponent[] {
	if (!w.pages?.length) return w.components;
	return w.pages.flatMap((p) => p.components);
}

/** Its components in order, each with how deep it is, walked with a stack (no recursion). */
export function walk(list: LayoutComponent[]): { c: LayoutComponent; depth: number }[] {
	const kids = new Map<string | null, LayoutComponent[]>();
	for (const c of list) {
		const at = kids.get(c.parent) ?? [];
		at.push(c);
		kids.set(c.parent, at);
	}
	const out: { c: LayoutComponent; depth: number }[] = [];
	const stack = [...(kids.get(null) ?? [])].reverse().map((c) => ({ c, depth: 0 }));
	while (stack.length) {
		const top = stack.pop()!;
		out.push(top);
		const inside = kids.get(top.c.id) ?? [];
		for (let i = inside.length - 1; i >= 0; i--) stack.push({ c: inside[i], depth: top.depth + 1 });
	}
	return out;
}

/** The rows a tree shows: what's inside a folded component is hidden. `kids` says whether it has
    any, to fold. */
export function shownRows(list: LayoutComponent[], folded: ReadonlySet<string>): { c: LayoutComponent; depth: number; kids: boolean }[] {
	const parents = new Set(list.map((c) => c.parent));
	const out: { c: LayoutComponent; depth: number; kids: boolean }[] = [];
	let hidden_below = Infinity;
	for (const r of walk(list)) {
		if (r.depth > hidden_below) continue;
		hidden_below = folded.has(r.c.id) ? r.depth : Infinity;
		out.push({ ...r, kids: parents.has(r.c.id) });
	}
	return out;
}

/** The containers a component is inside, the nearest first. */
export function ancestors(list: LayoutComponent[], id: string): string[] {
	const byId = new Map(list.map((c) => [c.id, c]));
	const out: string[] = [];
	for (let p = byId.get(id)?.parent ?? null; p && !out.includes(p); p = byId.get(p)?.parent ?? null) out.push(p);
	return out;
}

/** A component and everything inside it. */
export function subtree(list: LayoutComponent[], id: string): Set<string> {
	const out = new Set([id]);
	let grew = true;
	while (grew) {
		grew = false;
		for (const c of list) {
			if (c.parent && out.has(c.parent) && !out.has(c.id)) {
				out.add(c.id);
				grew = true;
			}
		}
	}
	return out;
}

export const childrenOf = (list: LayoutComponent[], parent: string | null) => list.filter((c) => c.parent === parent);

export const newId = () => Math.random().toString(36).slice(2, 10);

/** Whether a component is inside a Repeat that repeats its own components rather than a widget
    (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item), however deep: where an
    item binding shows the item's fields. Walked up its containers. */
export function inRepeat(list: LayoutComponent[], c: LayoutComponent): boolean {
	const byId = new Map(list.map((x) => [x.id, x]));
	let at = c.parent ? byId.get(c.parent) : undefined;
	for (let n = 0; at && n < list.length; n++) {
		if (at.type === 'repeat' && !at.widget) return true;
		at = at.parent ? byId.get(at.parent) : undefined;
	}
	return false;
}
