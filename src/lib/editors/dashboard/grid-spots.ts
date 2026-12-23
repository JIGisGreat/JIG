/* Where placements go on a dashboard's grid (docs/editors/dashboard/dashboards.md#layout), without
   the page: `settle` moves what a placement lands on down, `freeSpot` finds room, both inside the
   rows the engine keeps placements in. Tested in `grid-spots.test.ts`. */

import type { DashboardInfo, Placement } from './dashboards.svelte.ts';

type Box = Pick<Placement, 'x' | 'y' | 'w' | 'h'>;

/** The lowest row a placement may start on, and the most rows it may take: the engine's
    (`MAX_ROW` and `MAX_ROWS` in `engine/jig/dashboards.py`), which brings back what's past them. */
export const MAX_ROW = 10_000;
export const MAX_ROWS = 1_000;

/** A row a placement may start on, and a height it may take. */
export const rowIn = (y: number) => Math.max(0, Math.min(MAX_ROW, y));
export const rowsIn = (h: number) => Math.max(1, Math.min(MAX_ROWS, h));

const overlaps = (a: Box, b: Box) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/** The placements with `moved` where it now is, inside the rows (`rowIn`, `rowsIn`): whatever it
    lands on moves down below it, and whatever that lands on, and so on. `moved` itself stays put. */
export function settle(list: Placement[], moved: Placement): Placement[] {
	const out = list.map((p) => (p.id === moved.id ? { ...moved, y: rowIn(moved.y), h: rowsIn(moved.h) } : { ...p }));
	const stack = [out.find((p) => p.id === moved.id)!];
	while (stack.length) {
		const m = stack.pop()!;
		for (const p of out) {
			if (p.id === m.id || p.id === moved.id || !overlaps(p, m)) continue;
			p.y = m.y + m.h;
			stack.push(p);
		}
	}
	return out;
}

/** The first spot (top to bottom, left to right) where a placement of this size overlaps
    nothing. Only the top row and the rows just under a placement are tried: a free spot in any
    other row would be free a row higher too. So a very tall placement costs no more than a short
    one. None past `MAX_ROW`: with no room above it, the spot is there, and `settle` moves what's
    under it down. */
export function freeSpot(d: Pick<DashboardInfo, 'columns' | 'placements'>, w: number, h: number): { x: number; y: number } {
	w = Math.min(w, d.columns);
	h = rowsIn(h);
	const bottoms = [0, ...d.placements.map((p) => p.y + p.h)];
	const rows = [...new Set(bottoms)].filter((y) => y <= MAX_ROW).sort((a, b) => a - b);
	for (const y of rows) {
		for (let x = 0; x + w <= d.columns; x++) {
			const probe = { x, y, w, h };
			if (!d.placements.some((p) => overlaps(p, probe))) return { x, y };
		}
	}
	return { x: 0, y: rowIn(Math.max(...bottoms)) };
}
