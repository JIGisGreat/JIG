/* Align and distribute on a canvas (docs/editors/window/canvas-items.md#align-and-distribute):
   where each of several windows, notes, texts and pictures goes when their edges or middles are
   lined up, or they're spaced evenly, as Miro's and Figma's are (2ab6). */

/** Lined up by their lefts, centres, rights, tops, middles or bottoms, or spaced evenly across
    or down. */
export type Align = 'left' | 'centre' | 'right' | 'top' | 'middle' | 'bottom' | 'across' | 'down';

export interface Placed {
	id: string;
	x: number;
	y: number;
	w: number;
	h: number;
}

/** Each one's new place: lined up with the edge or middle of the box round them all, or, spaced,
    the first and last where they are and the gaps between all the same, in the order of their
    middles. */
export function aligned(items: Placed[], how: Align): Map<string, { x: number; y: number }> {
	const across = how === 'left' || how === 'centre' || how === 'right' || how === 'across';
	// Along one axis: where it starts and how long it is.
	const at = (p: Placed) => (across ? p.x : p.y);
	const len = (p: Placed) => (across ? p.w : p.h);
	const place = (p: Placed, v: number) => ({ x: across ? Math.round(v) : p.x, y: across ? p.y : Math.round(v) });
	const out = new Map<string, { x: number; y: number }>();
	if (how === 'across' || how === 'down') {
		const s = [...items].sort((a, b) => at(a) + len(a) / 2 - (at(b) + len(b) / 2));
		if (s.length < 3) return out;
		const first = s[0], last = s.at(-1)!;
		const gap = (at(last) + len(last) - at(first) - s.reduce((n, p) => n + len(p), 0)) / (s.length - 1);
		let v = at(first);
		for (const p of s) {
			out.set(p.id, place(p, v));
			v += len(p) + gap;
		}
		return out;
	}
	const lo = Math.min(...items.map(at));
	const hi = Math.max(...items.map((p) => at(p) + len(p)));
	for (const p of items) {
		const v = how === 'left' || how === 'top' ? lo : how === 'right' || how === 'bottom' ? hi - len(p) : (lo + hi - len(p)) / 2;
		out.set(p.id, place(p, v));
	}
	return out;
}
