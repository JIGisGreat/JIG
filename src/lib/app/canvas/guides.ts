/* Lining windows up on a canvas (docs/editors/window/canvases.md), as Miro's smart
   guides do: an edge or middle of what's moved snaps to one of another window's when it comes
   close, and a line shows them lined up. And where a new window goes beside another. No runes,
   so `npm run test:editor` tests it. All in the plane's units. */

export interface Box {
	x0: number;
	y0: number;
	x1: number;
	y1: number;
}

/** A line drawn while lined up: along `axis` 'x' it's upright at `at`, from `from` to `to`. */
export interface Guide {
	axis: 'x' | 'y';
	at: number;
	from: number;
	to: number;
}

/** The lines of what's being moved that snap, on each axis: all three to move a window, the
    edges dragged to resize one. */
export interface Lines {
	x: number[];
	y: number[];
}

/** A box's edges and middle on each axis. */
export const linesOf = (b: Box): Lines => ({ x: [b.x0, (b.x0 + b.x1) / 2, b.x1], y: [b.y0, (b.y0 + b.y1) / 2, b.y1] });

/** How far to move `moving`'s lines to snap them to the others' closest, within `tol` on each
    axis (0 where nothing is that close). */
export function snap(moving: Lines, others: Box[], tol: number): { dx: number; dy: number } {
	const best = (mine: number[], theirs: number[]) => {
		let d = 0;
		let gap = tol;
		for (const m of mine) for (const t of theirs) if (Math.abs(t - m) < gap || (d === 0 && Math.abs(t - m) <= gap)) [d, gap] = [t - m, Math.abs(t - m)];
		return d;
	};
	const all = others.map(linesOf);
	return { dx: best(moving.x, all.flatMap((l) => l.x)), dy: best(moving.y, all.flatMap((l) => l.y)) };
}

/** The guides for `box` where it lines up with the others, once snapped: each across both. */
export function guidesFor(box: Box, moving: Lines, others: Box[]): Guide[] {
	const out: Guide[] = [];
	const same = (a: number, b: number) => Math.abs(a - b) < 0.5;
	for (const o of others) {
		const theirs = linesOf(o);
		for (const at of moving.x) if (theirs.x.some((t) => same(t, at))) out.push({ axis: 'x', at, from: Math.min(box.y0, o.y0), to: Math.max(box.y1, o.y1) });
		for (const at of moving.y) if (theirs.y.some((t) => same(t, at))) out.push({ axis: 'y', at, from: Math.min(box.x0, o.x0), to: Math.max(box.x1, o.x1) });
	}
	return out;
}

const overlaps = (a: Box, b: Box) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

/** Where a new window of `w` by `h` goes beside `from`: to its right, its top lined up, past
    any window in the way, `gap` apart. */
export function besides(from: Box, w: number, h: number, others: Box[], gap: number): { x: number; y: number } {
	let x = from.x1 + gap;
	for (let i = 0; i <= others.length; i++) {
		const box = { x0: x, y0: from.y0, x1: x + w, y1: from.y0 + h };
		const hit = others.find((o) => overlaps(o, box));
		if (!hit) break;
		x = hit.x1 + gap;
	}
	return { x, y: from.y0 };
}
