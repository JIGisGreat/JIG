/* Marking a picture for Segment (docs/ai/models/editing-images.md#segmenting): a Marks input's Draw
   opens its picture in the pop-up Image Viewer, whose toolbar then has Point and Box, and what's
   drawn is the input's value, written to its node as each mark is made, so the workflow's undo
   takes it back. Points and boxes are in the picture's pixels, X from the left and Y from the
   bottom, as Sample counts them; the engine's `marks.py` reads the same value. */

import { closePopup, openPopup, popup } from '#lib/app/open-editor.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { showRef, type ImageFrom } from './image-space.svelte.ts';

/** A point is `[x, y, 1]` to include what's under it, `[x, y, 0]` to leave it out; a box is
    `[left, bottom, right, top]`. */
export interface Marks {
	points: number[][];
	boxes: number[][];
}

export type MarkTool = 'point' | 'box';

/** How far from a mark a press still hits it, in screen pixels. */
const REACH = 8;

const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

/** A value as Marks: what isn't a list of numbers is left out. */
export function marksOf(value: unknown): Marks {
	const v = (value && typeof value === 'object' ? value : {}) as Record<string, unknown>;
	const lists = (k: string, n: number) =>
		(Array.isArray(v[k]) ? (v[k] as unknown[]) : []).filter((x): x is number[] => Array.isArray(x) && x.length >= n && x.slice(0, n).every(finite));
	return {
		points: lists('points', 2).map((p) => [p[0], p[1], p.length > 2 && !p[2] ? 0 : 1]),
		boxes: lists('boxes', 4).map((b) => [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])])
	};
}

/** What's marked, in a word: for the widget's button. */
export const markCount = (m: Marks): number => m.points.length + m.boxes.length;

/** The input being marked: its picture, and its value read and written through its node. */
interface Target {
	ref: string;
	get: () => Marks;
	set: (marks: Marks) => void;
}

export const marking = $state<{ target: Target | null; tool: MarkTool | null }>({ target: null, tool: null });

/** Open `ref` in the pop-up Image Viewer to mark it, its marks `get` and `set`. */
export function startMarking(ref: string, from: ImageFrom | null, get: () => Marks, set: (marks: Marks) => void): void {
	const area = openPopup('image');
	showRef(area, ref, from);
	marking.target = { ref, get, set };
	marking.tool = 'point';
}

export function stopMarking(): void {
	marking.target = null;
	marking.tool = null;
	closePopup();
}

/** The target an Image Viewer area marks: the pop-up's, while it shows the picture marked. */
export function markingIn(area: string, ref: string | null): Target | null {
	const t = marking.target;
	return t && popup.open && area === popup.area.id && ref === t.ref ? t : null;
}

/** Where the canvas puts the picture: a pointer's place in its pixels (Y from the bottom), and
    how many screen pixels one of its pixels is. */
export interface MarkView {
	at: (e: { clientX: number; clientY: number }) => { x: number; y: number };
	scale: () => number;
}

/** Drawing marks with Point and Box on the canvas of the area marking. */
export class MarkEditing {
	view: MarkView | null = null;
	/** The box being dragged, from where it was pressed to the pointer. */
	dragging = $state<number[] | null>(null);

	constructor(private target: () => Target | null) {}

	get marks(): Marks | null {
		const t = this.target();
		return t ? t.get() : null;
	}

	/** The mark under a pointer: a point, or a box's edge. */
	hit(e: { clientX: number; clientY: number }): { kind: 'points' | 'boxes'; index: number } | null {
		const m = this.marks;
		if (!m || !this.view) return null;
		const p = this.view.at(e);
		const reach = REACH / this.view.scale();
		const point = m.points.findLastIndex((q) => Math.hypot(q[0] - p.x, q[1] - p.y) <= reach);
		if (point >= 0) return { kind: 'points', index: point };
		const box = m.boxes.findLastIndex(([l, b, r, t]) => {
			const inside = p.x >= l - reach && p.x <= r + reach && p.y >= b - reach && p.y <= t + reach;
			const near = Math.min(Math.abs(p.x - l), Math.abs(p.x - r), Math.abs(p.y - b), Math.abs(p.y - t)) <= reach;
			return inside && near;
		});
		return box >= 0 ? { kind: 'boxes', index: box } : null;
	}

	/** A press: true if it was a mark tool's. Point adds a point (Ctrl to leave out what's under
	    it, as Blender's Ctrl takes away), Box starts a box. */
	down(e: PointerEvent): boolean {
		const t = this.target();
		if (!t || !this.view || !marking.tool || e.button !== 0) return false;
		const p = this.view.at(e);
		const m = t.get();
		if (marking.tool === 'point') {
			t.set({ ...m, points: [...m.points, [round(p.x), round(p.y), e.ctrlKey || e.metaKey ? 0 : 1]] });
		} else this.dragging = [p.x, p.y, p.x, p.y];
		return true;
	}

	move(e: PointerEvent): boolean {
		if (!this.dragging || !this.view) return false;
		const p = this.view.at(e);
		this.dragging = [this.dragging[0], this.dragging[1], p.x, p.y];
		return true;
	}

	up(): boolean {
		const d = this.dragging;
		if (!d) return false;
		this.dragging = null;
		const t = this.target();
		const box = [Math.min(d[0], d[2]), Math.min(d[1], d[3]), Math.max(d[0], d[2]), Math.max(d[1], d[3])].map(round);
		// A click without a drag makes no box.
		if (t && box[2] - box[0] >= 1 && box[3] - box[1] >= 1) {
			const m = t.get();
			t.set({ ...m, boxes: [...m.boxes, box] });
		}
		return true;
	}

	remove(at: { kind: 'points' | 'boxes'; index: number }): void {
		const t = this.target();
		if (!t) return;
		const m = t.get();
		t.set({ ...m, [at.kind]: m[at.kind].filter((_, i) => i !== at.index) });
	}

	clear(): void {
		this.target()?.set({ points: [], boxes: [] });
	}

	/** What right-clicking the picture offers first: Delete Mark over one, and Clear Marks. */
	items(e: { clientX: number; clientY: number }): MenuButtonItem[] {
		const hit = this.hit(e);
		return [
			...(hit ? [{ id: 'delete_mark', label: t('Delete Mark'), icon: 'lucide:x', onclick: () => this.remove(hit) }] : []),
			{ id: 'clear_marks', label: t('Clear Marks'), icon: 'lucide:eraser', onclick: () => this.clear() }
		];
	}
}

/** A mark's place to a tenth of a pixel. */
const round = (v: number) => Math.round(v * 10) / 10;
