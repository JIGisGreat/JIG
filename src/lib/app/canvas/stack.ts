/* A canvas's stack (docs/editors/window/canvas-items.md#order-on-a-canvas): its windows, notes,
   texts and pictures in one order, back to front, as Miro's board has (4ab0). `Canvas.order` keeps
   it by id; what it doesn't list goes on top, its notes under its windows, so a canvas from before
   it had one stacks as it did. Frames lie behind everything, the larger behind, so one inside
   another is over it. Annotations lie just under the backmost window they touch, so no mark is over
   an editor, and over everything when they touch none. */

import type { Canvas, CanvasWindow } from '../layout.svelte.ts';
import { BAR } from './view.ts';

/** Order's four: Bring to Front, Bring Forward, Send Backward and Send to Back. */
export type Order = 'front' | 'forward' | 'backward' | 'back';

type Stacked = Pick<Canvas, 'windows' | 'notes' | 'order'>;

/** Every window's and note's id, back to front, the frames first. */
export function stackOf(canvas: Stacked): string[] {
	const all = [...(canvas.notes ?? []), ...canvas.windows].map((x) => x.id);
	const here = new Set(all);
	const listed = [...new Set(canvas.order ?? [])].filter((id) => here.has(id));
	const seen = new Set(listed);
	const stack = [...listed, ...all.filter((id) => !seen.has(id))];
	const frames = new Map((canvas.notes ?? []).filter((n) => n.kind === 'frame').map((f) => [f.id, f.w * f.h]));
	if (!frames.size) return stack;
	const back = stack.filter((id) => frames.has(id)).sort((a, b) => frames.get(b)! - frames.get(a)!);
	return [...back, ...stack.filter((id) => !frames.has(id))];
}

/** The stack with `ids` moved, each keeping its place among the others moved: to the front or the
    back, or one place past the next one not moved. */
export function reorder(stack: string[], ids: string[], how: Order): string[] {
	const moved = new Set(ids);
	if (how === 'front' || how === 'back') {
		const rest = stack.filter((id) => !moved.has(id));
		const these = stack.filter((id) => moved.has(id));
		return how === 'front' ? [...rest, ...these] : [...these, ...rest];
	}
	const s = [...stack];
	const swap = (i: number) => ([s[i], s[i + 1]] = [s[i + 1], s[i]]);
	if (how === 'forward') {
		for (let i = s.length - 2; i >= 0; i--) if (moved.has(s[i]) && !moved.has(s[i + 1])) swap(i);
	} else {
		for (let i = 0; i < s.length - 1; i++) if (!moved.has(s[i]) && moved.has(s[i + 1])) swap(i);
	}
	return s;
}

type Rect = { x: number; y: number; w: number; h: number };

/** The `z-index` each is drawn at, the annotations' just under the backmost window one of
    `marks` (the strokes' bounds) touches, its title bar too (on top with none), and one over them
    all, for the guides. Even for what's stacked, so the annotations' fits between. */
export function layers(canvas: Pick<Canvas, 'windows'>, stack: string[], marks: Rect[] = []): { z: Map<string, number>; strokes: number; top: number } {
	const meets = (m: Rect, w: Rect) => m.x < w.x + w.w && w.x < m.x + m.w && m.y < w.y + w.h && w.y - BAR < m.y + m.h;
	const windows = new Set(canvas.windows.filter((w) => marks.some((m) => meets(m, w))).map((w) => w.id));
	const z = new Map(stack.map((id, i) => [id, 2 * i + 2]));
	const first = stack.findIndex((id) => windows.has(id));
	return { z, strokes: 2 * (first < 0 ? stack.length : first) + 1, top: 2 * stack.length + 2 };
}

/** The window in front, where one is opened beside the one in use. */
export function frontWindow(canvas: Stacked): CanvasWindow | undefined {
	const stack = stackOf(canvas);
	for (let i = stack.length - 1; i >= 0; i--) {
		const win = canvas.windows.find((w) => w.id === stack[i]);
		if (win) return win;
	}
	return undefined;
}
