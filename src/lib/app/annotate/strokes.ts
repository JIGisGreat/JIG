/* Annotation strokes (docs/editors/annotations.md), Blender's Annotate tool's: freehand marks,
   lines and polygons kept as points, smoothed and thinned as they're kept, and erased a part at a
   time. Shared by a canvas's plane and the Node Editor's. No runes, so
   `npm run test:editor` tests it. */

import { MARK_COLOURS } from '../mark-colours.ts';

export interface Point {
	x: number;
	y: number;
}

/** A stroke: its points one after another as `[x0, y0, x1, y1, …]` in its surface's units, so it
    scales with them; a single point is kept twice, a dot. Its points are replaced, never
    changed in place, as what's worked out from them is kept (`strokeBounds`, `polyline`). */
export interface Stroke {
	id: string;
	points: number[];
	/** One of the design system's palettes (`PEN_COLOURS`); unset is the first. */
	colour?: string;
	/** Its width in the surface's units; unset is `PEN_THICKNESS`. */
	thickness?: number;
}

/** The palettes a stroke can be drawn in, a note's (`MARK_COLOURS`), the first a new canvas's
    pen, near Blender's annotation colour. */
export const PEN_COLOURS = ['cyan', ...MARK_COLOURS.filter((c) => c !== 'cyan')] as const;

/** A stroke's width when unset, and the range it's set in, as Blender's annotation thickness. */
export const PEN_THICKNESS = 3;
export const PEN_THICKNESS_MIN = 1;
export const PEN_THICKNESS_MAX = 10;

/** A stroke's colour as CSS, its palette's middle step, which reads in either theme; a hex
    colour, an image's annotation layer's, as it is. */
export const penColour = (c: string | undefined): string =>
	c?.startsWith('#') ? c : `var(--primitive-${c && (PEN_COLOURS as readonly string[]).includes(c) ? c : PEN_COLOURS[0]}-400)`;

/** How far, in pixels on screen, the pointer moves before a freehand stroke takes another point,
    as Blender's Radius. */
export const SAMPLE_PX = 2;

/** How far, in pixels on screen, the eraser reaches, as Blender's eraser radius. */
export const ERASER_PX = 20;

/** How far, in pixels on screen, a kept stroke may stray from what was drawn as it's thinned. */
const THIN_PX = 0.6;

const pointsOf = (flat: number[]): Point[] => {
	const out: Point[] = [];
	for (let i = 0; i + 1 < flat.length; i += 2) out.push({ x: flat[i], y: flat[i + 1] });
	return out;
};

const round = (v: number) => Math.round(v * 100) / 100;
const flatOf = (pts: Point[]): number[] => pts.flatMap((p) => [round(p.x), round(p.y)]);

/** Each point but the ends moved toward its neighbours, once, as Blender smooths a stroke. */
export function smooth(pts: Point[]): Point[] {
	if (pts.length < 3) return pts;
	return pts.map((p, i) => {
		if (i === 0 || i === pts.length - 1) return p;
		const a = pts[i - 1];
		const b = pts[i + 1];
		return { x: (a.x + 2 * p.x + b.x) / 4, y: (a.y + 2 * p.y + b.y) / 4 };
	});
}

/** The distance from a point to a segment. */
export function toSegment(p: Point, a: Point, b: Point): number {
	const dx = b.x - a.x;
	const dy = b.y - a.y;
	const len = dx * dx + dy * dy;
	const t = len ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / len)) : 0;
	return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
}

/** The fewest points that stay within `tol` of the line drawn (Ramer–Douglas–Peucker), with an
    explicit stack rather than recursion, for a long stroke. */
export function thin(pts: Point[], tol: number): Point[] {
	if (pts.length < 3) return pts;
	const keep = new Uint8Array(pts.length);
	keep[0] = keep[pts.length - 1] = 1;
	const stack: [number, number][] = [[0, pts.length - 1]];
	while (stack.length) {
		const [i, j] = stack.pop()!;
		let far = -1;
		let most = tol;
		for (let k = i + 1; k < j; k++) {
			const d = toSegment(pts[k], pts[i], pts[j]);
			if (d > most) [far, most] = [k, d];
		}
		if (far < 0) continue;
		keep[far] = 1;
		stack.push([i, far], [far, j]);
	}
	return pts.filter((_, i) => keep[i]);
}

/** A freehand stroke as it's kept: smoothed, then thinned to within a fraction of a pixel at
    the `scale` it was drawn at (pixels on screen per unit). A lone point is a dot. */
export function keptPoints(pts: Point[], scale: number, freehand = true): number[] {
	if (!pts.length) return [];
	if (pts.length === 1) return flatOf([pts[0], pts[0]]);
	return flatOf(freehand ? thin(smooth(pts), THIN_PX / scale) : pts);
}

// What's worked out from a stroke's points, kept by the list of points: a kept stroke's points
// are replaced, never changed in place, and reading them goes through a proxy for each number
// when they're a canvas's, so its 500 strokes took about 80 ms each time they were drawn (E118).
const boxes = new WeakMap<number[], [number, number, number, number]>();
const lines = new WeakMap<number[], string>();

/** A stroke's rectangle, its width taken in. */
export function strokeBounds(s: Stroke): { x: number; y: number; w: number; h: number } {
	let box = boxes.get(s.points);
	if (!box) {
		const p = s.points.slice();
		let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
		for (let i = 0; i + 1 < p.length; i += 2) {
			x0 = Math.min(x0, p[i]);
			x1 = Math.max(x1, p[i]);
			y0 = Math.min(y0, p[i + 1]);
			y1 = Math.max(y1, p[i + 1]);
		}
		boxes.set(s.points, (box = [x0, y0, x1, y1]));
	}
	const [x0, y0, x1, y1] = box;
	const r = (s.thickness ?? PEN_THICKNESS) / 2;
	return { x: x0 - r, y: y0 - r, w: x1 - x0 + 2 * r, h: y1 - y0 + 2 * r };
}

/** A stroke's points as an SVG polyline's `points`. */
export function polyline(flat: number[]): string {
	const kept = lines.get(flat);
	if (kept !== undefined) return kept;
	let out = '';
	for (let i = 0; i + 1 < flat.length; i += 2) out += `${i ? ' ' : ''}${flat[i]},${flat[i + 1]}`;
	lines.set(flat, out);
	return out;
}

/** The strokes with what's within `r` of `at` erased, as Blender's eraser does: a stroke
    touched is cut there, each part left kept as a stroke of its own (the first keeping its id,
    the rest given `newId()`), and one left with no part goes. The same array when nothing was
    touched. */
export function erase(strokes: Stroke[], at: Point, r: number, newId: () => string): Stroke[] {
	let changed = false;
	const out: Stroke[] = [];
	for (const s of strokes) {
		const pts = pointsOf(s.points);
		const touched = pts.some((p, i) => toSegment(at, p, pts[Math.min(i + 1, pts.length - 1)]) <= r);
		if (!touched) {
			out.push(s);
			continue;
		}
		changed = true;
		// Segments the eraser crosses are cut into steps shorter than it, so a long line loses only its middle.
		const dense: Point[] = [];
		pts.forEach((p, i) => {
			dense.push(p);
			const q = pts[i + 1];
			if (!q || toSegment(at, p, q) > r) return;
			const n = Math.ceil(Math.hypot(q.x - p.x, q.y - p.y) / (r / 2));
			for (let k = 1; k < n; k++) dense.push({ x: p.x + ((q.x - p.x) * k) / n, y: p.y + ((q.y - p.y) * k) / n });
		});
		let run: Point[] = [];
		const parts: Point[][] = [];
		for (const p of dense) {
			if (Math.hypot(p.x - at.x, p.y - at.y) <= r) {
				if (run.length > 1) parts.push(run);
				run = [];
			} else run.push(p);
		}
		if (run.length > 1) parts.push(run);
		parts.forEach((part, i) => out.push({ ...s, id: i ? newId() : s.id, points: flatOf(part) }));
	}
	return changed ? out : strokes;
}

/** What a new stroke is drawn with, Blender's annotation colour and thickness. */
export interface Pen {
	colour?: string;
	thickness?: number;
}

/** Change the pen new strokes are drawn with, kept by `owner` (a canvas, a node editor area);
    not a step, as a tool's settings aren't. Unset is the default. */
export function putPen(owner: { pen?: Pen }, pen: Pen): void {
	const out: Pen = {};
	if (pen.colour) out.colour = pen.colour;
	if (pen.thickness) out.thickness = pen.thickness;
	owner.pen = out;
}
