/* Placing components on a fixed-size page (docs/editors/layout-editor/pages.md#placing-on-a-page),
   each an undo step through `updateLayout`: their places as dragged, typed or nudged, aligned and
   distributed, and the page's size. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { updateLayout, type LayoutComponent, type LayoutInfo, type PageSize } from './layouts.svelte.ts';
import { ALIGN_NAMES } from '#lib/app/canvas/align.svelte.ts';
import { alignBoxes, newBox, round, type Align, type Box } from './page-geometry.ts';

const copyList = (w: LayoutInfo): LayoutComponent[] => JSON.parse(JSON.stringify(w.components));

/** The components on the page itself that `ids` are or are in, with a place, in order: what a
    drag, the arrow keys, Align and Distribute move. */
export function placedRoots(w: LayoutInfo, ids: Iterable<string>): LayoutComponent[] {
	const byId = new Map(w.components.map((c) => [c.id, c]));
	const roots = new Set<string>();
	for (const id of ids) {
		let c = byId.get(id);
		for (let n = 0; c?.parent && n < byId.size; n++) c = byId.get(c.parent);
		if (c) roots.add(c.id);
	}
	return w.components.filter((c) => roots.has(c.id) && c.box);
}

/** Set their places, as one step; `typed` makes a run of them one (the arrow keys, a field). */
export function placeBoxes(w: LayoutInfo, boxes: Record<string, Box>, name: string, typed = false): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	let changed = false;
	for (const c of list) {
		const b = boxes[c.id];
		if (!b || c.parent) continue;
		const next = round(b);
		if (c.box && next.x === c.box.x && next.y === c.box.y && next.w === c.box.w && next.h === c.box.h) continue;
		c.box = next;
		changed = true;
	}
	return changed ? updateLayout(w, { components: list }, name, typed) : null;
}

/** Let them flow in the page's column, under what has a place, as one step: their places taken
    away (docs/editors/layout-editor/pages.md#placing-on-a-page). */
export function flowComponents(w: LayoutInfo, ids: string[]): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	const chosen = new Set(placedRoots(w, ids).map((c) => c.id));
	if (!chosen.size) return null;
	for (const c of list) if (chosen.has(c.id)) delete c.box;
	return updateLayout(w, { components: list }, t(['Flow {n} Component', 'Flow {n} Components'], { n: chosen.size }));
}

/** Those of `ids` on the page itself that flow, given places, as one step: each a step across
    and down from what's placed, as one added is. */
export function placeComponents(w: LayoutInfo, ids: string[]): Promise<LayoutInfo | null> | null {
	const page = w.page;
	if (!page) return null;
	const chosen = new Set(ids);
	const taken = w.components.flatMap((c) => (c.box ? [c.box] : []));
	const boxes: Record<string, Box> = {};
	for (const c of w.components) {
		if (!chosen.has(c.id) || c.parent || c.box) continue;
		taken.push((boxes[c.id] = newBox(page, taken)));
	}
	const n = Object.keys(boxes).length;
	return n ? placeBoxes(w, boxes, t(['Place {n} Component', 'Place {n} Components'], { n })) : null;
}

/** How many of `ids` on the page itself flow: what Place would place. */
export function flowingCount(w: LayoutInfo, ids: string[]): number {
	const chosen = new Set(ids);
	return w.components.filter((c) => chosen.has(c.id) && !c.parent && !c.box).length;
}

const boxesOf = (list: LayoutComponent[]): Record<string, Box> => Object.fromEntries(list.map((c) => [c.id, c.box!]));

/** Line them up, one with the page and several with each other, or space three or more evenly,
    as a canvas's are. */
export function alignComponents(w: LayoutInfo, ids: string[], how: Align): void {
	const roots = placedRoots(w, ids);
	if (!roots.length || !w.page) return;
	void placeBoxes(w, alignBoxes(boxesOf(roots), how, w.page), ALIGN_NAMES[how]());
}

/** Nudge them by the arrow keys, a run of presses one step. */
export function nudgeComponents(w: LayoutInfo, ids: string[], dx: number, dy: number): boolean {
	const roots = placedRoots(w, ids);
	if (!roots.length) return false;
	const boxes = Object.fromEntries(roots.map((c) => [c.id, { ...c.box!, x: c.box!.x + dx, y: c.box!.y + dy }]));
	void placeBoxes(w, boxes, t('Nudge'), true);
	return true;
}

/** The page's size, or none, a layout that flows: then what had a place loses it, as the engine
    keeps places only on a page with a size. A Page given a size isn't drawn in its Web Template,
    which flows (docs/library/sites/building-a-site.md#slots). */
export function setPageSize(w: LayoutInfo, size: PageSize | null, typed = false): void {
	if (size) {
		const page = { w: Math.round(size.w), h: Math.round(size.h) };
		void updateLayout(w, w.template ? { page, template: null } : { page }, t('Change Page Size'), typed);
		return;
	}
	const unplace = (list: LayoutComponent[]) => list.map(({ box: _b, ...c }) => c);
	if (w.pages?.length) {
		const pages = JSON.parse(JSON.stringify(w.pages)) as LayoutInfo['pages'];
		void updateLayout(w, { page: null, pages: pages.map((p) => ({ ...p, components: unplace(p.components) })) }, t('Change Page Size'));
	} else void updateLayout(w, { page: null, components: unplace(copyList(w)) }, t('Change Page Size'));
}
