/* Joining windows on a canvas (docs/editors/window/canvases.md): a window moved by its
   title bar onto the edge of another joins it, its layout set beside the other's, as an area
   dragged out over a neighbour joins it. Which edge the pointer is at, and the window they
   make. No runes, so `npm run test:editor` tests it. All in the plane's units. */

import type { Box } from './guides.ts';
import type { Point } from './view.ts';

/** The edge of a window another joins at, as the compass has them. */
export type Side = 'n' | 's' | 'e' | 'w';

/** The edge of `box` the point is near, inside it and within `reach` of the edge (a quarter of
    a small window at most, so it keeps a middle where nothing joins); null elsewhere. */
export function dockSide(box: Box, p: Point, reach: number): Side | null {
	if (p.x < box.x0 || p.x > box.x1 || p.y < box.y0 || p.y > box.y1) return null;
	const r = Math.min(reach, (box.x1 - box.x0) / 4, (box.y1 - box.y0) / 4);
	const near: [Side, number][] = [
		['w', p.x - box.x0],
		['e', box.x1 - p.x],
		['n', p.y - box.y0],
		['s', box.y1 - p.y]
	];
	const [side, d] = near.reduce((a, b) => (b[1] < a[1] ? b : a));
	return d <= r ? side : null;
}

/** What `target` becomes with `moving` joined at its `side`: it grows by the other's width (or
    height), keeping its own along the edge; `part` is where the joined layout goes, and `ratio`
    the first part's share of the split, the first being the one at the left or top. */
export function joined(target: Box, moving: Box, side: Side): { box: Box; part: Box; ratio: number } {
	const tw = target.x1 - target.x0;
	const th = target.y1 - target.y0;
	const mw = moving.x1 - moving.x0;
	const mh = moving.y1 - moving.y0;
	const t = target;
	switch (side) {
		case 'e':
			return { box: { ...t, x1: t.x1 + mw }, part: { ...t, x0: t.x1, x1: t.x1 + mw }, ratio: tw / (tw + mw) };
		case 'w':
			return { box: { ...t, x0: t.x0 - mw }, part: { ...t, x0: t.x0 - mw, x1: t.x0 }, ratio: mw / (tw + mw) };
		case 's':
			return { box: { ...t, y1: t.y1 + mh }, part: { ...t, y0: t.y1, y1: t.y1 + mh }, ratio: th / (th + mh) };
		case 'n':
			return { box: { ...t, y0: t.y0 - mh }, part: { ...t, y0: t.y0 - mh, y1: t.y0 }, ratio: mh / (th + mh) };
	}
}
