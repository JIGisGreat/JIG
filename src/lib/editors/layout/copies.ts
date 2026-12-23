/* Components copied (docs/editors/layout-editor/the-editor.md): a page's, and Duplicate's,
   each given a new id, what's inside one kept inside its copy, and a binding to a control among
   them bound to the control's copy. Without the page or the engine, tested beside it. */

import type { Binding } from '#lib/graph/bindings.ts';
import type { LayoutComponent } from './layout-types.ts';
import { newId, subtree } from './tree.ts';

/** Copies of `components`, by the new ids `ids` gives each (one it doesn't name keeps its own). */
export function copiedComponents(components: LayoutComponent[], ids: Map<string, string>): LayoutComponent[] {
	const rebind = (b: Binding): Binding =>
		b.kind === 'control' && b.component && ids.has(b.component) ? { ...b, component: ids.get(b.component) } : b;
	const each = (bs: Record<string, Binding> | undefined) => bs && Object.fromEntries(Object.entries(bs).map(([k, b]) => [k, rebind(b)]));
	return components.map((c): LayoutComponent => {
		const copy: LayoutComponent = { ...structuredClone(c), id: ids.get(c.id) ?? c.id, parent: c.parent === null ? null : (ids.get(c.parent) ?? c.parent), props: each(c.props)! };
		if (c.params) copy.params = each(c.params);
		return copy;
	});
}

/** On a fixed-size page, how far a copy is placed from what it copies, in pixels, so it's seen. */
export const DUPLICATE_OFFSET = 16;

/** Duplicate: the list with a copy of each of `chosen` (with what's inside it) right after it, in
    the same container, and the copies' ids, in order. One inside another chosen is copied with
    it, not again. A copy placed on a page is moved down and right a little. */
export function duplicated(list: LayoutComponent[], chosen: string[], id: () => string = newId): { list: LayoutComponent[]; made: string[] } {
	const picked = new Set(chosen);
	const byId = new Map(list.map((c) => [c.id, c]));
	const within = (c: LayoutComponent) => {
		for (let at = c.parent, n = 0; at && n < list.length; at = byId.get(at)?.parent ?? null, n++) if (picked.has(at)) return true;
		return false;
	};
	const tops = list.filter((c) => picked.has(c.id) && !within(c));
	let out = [...list];
	const made: string[] = [];
	for (const top of tops) {
		const inside = subtree(out, top.id);
		const group = out.filter((c) => inside.has(c.id));
		const ids = new Map(group.map((c) => [c.id, id()]));
		const copies = copiedComponents(group, ids);
		const first = copies[0];
		if (first.box) first.box = { ...first.box, x: first.box.x + DUPLICATE_OFFSET, y: first.box.y + DUPLICATE_OFFSET };
		// After the last of it in the flat list, so the copy follows it in its container.
		const last = out.reduce((at, c, i) => (inside.has(c.id) ? i : at), -1);
		out = [...out.slice(0, last + 1), ...copies, ...out.slice(last + 1)];
		made.push(first.id);
	}
	return { list: out, made };
}
