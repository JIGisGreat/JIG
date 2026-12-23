/* Placing components on a fixed-size page (docs/editors/layout-editor/pages.md#placing-on-a-page):
   the page sizes offered, snapping a moved or resized box to the page's edges and centre and to the
   other components' with guides, as a canvas's windows snap (app/canvas/guides.ts), and aligning
   and distributing as a canvas's are (app/canvas/align.ts), in the page's own pixels. No runes,
   page or language here, so it's tested beside it (page-geometry.test.ts); the sizes' names are
   PageSizeSection.svelte's. */

import { aligned, type Align } from '#lib/app/canvas/align.ts';
import { guidesFor, linesOf, snap, type Box as Edges, type Guide, type Lines } from '#lib/app/canvas/guides.ts';
import type { PageSize } from './layout-types.ts';

export type { Align, Guide };

export interface Box { x: number; y: number; w: number; h: number }

/** The page sizes offered, in CSS pixels at 96 to the inch; a slide's as PowerPoint's. */
export const PAGE_SIZES: { id: string; size: PageSize }[] = [
	{ id: 'a4', size: { w: 794, h: 1123 } },
	{ id: 'a4-landscape', size: { w: 1123, h: 794 } },
	{ id: 'letter', size: { w: 816, h: 1056 } },
	{ id: 'letter-landscape', size: { w: 1056, h: 816 } },
	{ id: 'slides-16-9', size: { w: 1280, h: 720 } },
	{ id: 'slides-4-3', size: { w: 960, h: 720 } }
];

/** The offered size a page is, else `custom`, or `none` without one. */
export function sizeId(size: PageSize | null): string {
	if (!size) return 'none';
	return PAGE_SIZES.find((p) => p.size.w === size.w && p.size.h === size.h)?.id ?? 'custom';
}

/** The smallest a box is made by a handle, and the most a page is (the engine's). */
export const MIN_BOX = 8;
export const MAX_PAGE = 20_000;

/** How near, in the screen's pixels, an edge comes to another before it snaps there, as on a
    canvas. */
export const SNAP_PX = 6;

export const round = (b: Box): Box => ({ x: Math.round(b.x), y: Math.round(b.y), w: Math.max(1, Math.round(b.w)), h: Math.max(1, Math.round(b.h)) });

const edges = (b: Box): Edges => ({ x0: b.x, y0: b.y, x1: b.x + b.w, y1: b.y + b.h });

/** What holds them all. */
export function bounds(boxes: Box[]): Box {
	const x = Math.min(...boxes.map((b) => b.x));
	const y = Math.min(...boxes.map((b) => b.y));
	return { x, y, w: Math.max(...boxes.map((b) => b.x + b.w)) - x, h: Math.max(...boxes.map((b) => b.y + b.h)) - y };
}

/** What a box snaps to: the page, its edges and centre, and the other boxes. */
export const snapTargets = (page: PageSize, others: Box[]): Edges[] => [{ x0: 0, y0: 0, x1: page.w, y1: page.h }, ...others.map(edges)];

/** A box moved: its nearest edge or middle snapped to a target's within `tol` (0 doesn't snap),
    and the guides it then lines up along. */
export function snapMove(b: Box, targets: Edges[], tol: number): { box: Box; guides: Guide[] } {
	const s = tol ? snap(linesOf(edges(b)), targets, tol) : { dx: 0, dy: 0 };
	const box = { ...b, x: b.x + s.dx, y: b.y + s.dy };
	return { box, guides: tol ? guidesFor(edges(box), linesOf(edges(box)), targets) : [] };
}

/** A handle: the edges it moves, n, s, e and w, one or two. */
export type Handle = 'n' | 's' | 'e' | 'w' | 'ne' | 'nw' | 'se' | 'sw';
export const HANDLES: Handle[] = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'];

/** A box resized by dragging `handle` by `dx`, `dy`, the edges it moves snapped as a canvas's
    window's are and no nearer the opposite ones than `MIN_BOX`. */
export function resize(from: Box, handle: Handle, dx: number, dy: number, targets: Edges[] = [], tol = 0): { box: Box; guides: Guide[] } {
	let x0 = from.x, y0 = from.y, x1 = from.x + from.w, y1 = from.y + from.h;
	const e = handle;
	if (e.includes('w')) x0 = Math.min(x1 - MIN_BOX, x0 + dx);
	if (e.includes('e')) x1 = Math.max(x0 + MIN_BOX, x1 + dx);
	if (e.includes('n')) y0 = Math.min(y1 - MIN_BOX, y0 + dy);
	if (e.includes('s')) y1 = Math.max(y0 + MIN_BOX, y1 + dy);
	const lines: Lines = { x: e.includes('w') ? [x0] : e.includes('e') ? [x1] : [], y: e.includes('n') ? [y0] : e.includes('s') ? [y1] : [] };
	const s = tol ? snap(lines, targets, tol) : { dx: 0, dy: 0 };
	if (e.includes('w')) x0 = Math.min(x1 - MIN_BOX, x0 + s.dx);
	if (e.includes('e')) x1 = Math.max(x0 + MIN_BOX, x1 + s.dx);
	if (e.includes('n')) y0 = Math.min(y1 - MIN_BOX, y0 + s.dy);
	if (e.includes('s')) y1 = Math.max(y0 + MIN_BOX, y1 + s.dy);
	const box = { x0, y0, x1, y1 };
	const moved: Lines = { x: lines.x.length ? [e.includes('w') ? x0 : x1] : [], y: lines.y.length ? [e.includes('n') ? y0 : y1] : [] };
	return { box: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 }, guides: tol ? guidesFor(box, moved, targets) : [] };
}

/** Boxes lined up by an edge or middle, or three or more spaced evenly (`across`, `down`), as a
    canvas's are: one alone is lined up with the page. */
export function alignBoxes(boxes: Record<string, Box>, how: Align, page: PageSize): Record<string, Box> {
	const list = Object.entries(boxes);
	if (list.length === 1 && how !== 'across' && how !== 'down') {
		const [id, b] = list[0];
		const x = how === 'left' ? 0 : how === 'centre' ? (page.w - b.w) / 2 : how === 'right' ? page.w - b.w : b.x;
		const y = how === 'top' ? 0 : how === 'middle' ? (page.h - b.h) / 2 : how === 'bottom' ? page.h - b.h : b.y;
		return { [id]: round({ ...b, x, y }) };
	}
	const got = aligned(list.map(([id, b]) => ({ id, ...b })), how);
	return Object.fromEntries(list.filter(([id]) => got.has(id)).map(([id, b]) => [id, { ...b, ...got.get(id)! }]));
}

/** The space left between a new box and one it's put under. */
const NEW_GAP = 16;

/** Where a component added to the page goes: centred across, at the middle when that's free, else
    under what it would cover, the first place down the page it covers nothing; when the page has
    no such place, a step down and across from any already at the centre, so it isn't hidden. */
export function newBox(page: PageSize, taken: Box[]): Box {
	const w = Math.min(320, Math.round(page.w * 0.8));
	const h = Math.min(160, Math.round(page.h * 0.8));
	let x = Math.round((page.w - w) / 2);
	let y = Math.round((page.h - h) / 2);
	const covered = (top: number) => taken.filter((b) => x < b.x + b.w && b.x < x + w && top < b.y + b.h && b.y < top + h);
	// Down from the middle, then from the top: each try under the lowest box the last one covered.
	for (const start of [y, 0]) {
		let top = start;
		for (let hit = covered(top); top + h <= page.h; hit = covered(top)) {
			if (!hit.length) return { x, y: top, w, h };
			top = Math.max(...hit.map((b) => b.y + b.h)) + NEW_GAP;
		}
	}
	while (taken.some((b) => b.x === x && b.y === y) && x + w < page.w && y + h < page.h) {
		x += 24;
		y += 24;
	}
	return { x, y, w, h };
}
