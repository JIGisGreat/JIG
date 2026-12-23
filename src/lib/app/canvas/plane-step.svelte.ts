/* An undo step for what's drawn on a canvas's plane, its notes (./notes.svelte.ts), its strokes
   (./annotations.svelte.ts) or its stack's order (./order.svelte.ts): the list before and after,
   put back on the canvas found again by its workspace's id. A move, a resize or a change of
   frames (./arrange.svelte.ts, ./frames.svelte.ts) keeps the windows' places too. */

import type { Canvas, CanvasNote, Workspace } from '../layout.svelte.ts';
import { fitFrames } from './frames.ts';
import { layout } from '../layout/store.svelte.ts';
import { history } from '../undo.svelte.ts';

/** What a step keeps of the plane. */
export type PlaneList = 'notes' | 'strokes' | 'order';

/** A plain copy, through JSON: `$state.snapshot` clones each number on its own, slow for many
    strokes' points. */
export const plain = <T>(v: T[] | undefined): T[] => JSON.parse(JSON.stringify(v ?? []));

/** The canvas's `list` changed from `before`: an undo step, unless nothing did. */
export function planeStep<K extends PlaneList>(ws: Workspace, list: K, name: string, before: NonNullable<Canvas[K]>, into = history.into, deletes = false): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	const after = plain<unknown>(canvas[list]) as NonNullable<Canvas[K]>;
	if (JSON.stringify(after) === JSON.stringify(before)) return;
	const find = () => layout.workspaces.find((w) => w.id === ws.id);
	const put = (v: NonNullable<Canvas[K]>) => {
		const c = find()?.canvas;
		if (c) c[list] = structuredClone(v);
	};
	history.push({ name, undo: () => put(before), redo: () => put(after), where: () => find()?.name, deletes }, into);
}

/** What an arranging step keeps: the notes, and each window's box and frame. */
export interface Arranged {
	notes: CanvasNote[];
	windows: { id: string; x: number; y: number; w: number; h: number; frame?: string }[];
}

export const arrangedNow = (canvas: Canvas): Arranged => ({
	notes: plain(canvas.notes),
	windows: canvas.windows.map(({ id, x, y, w, h, frame }) => ({ id, x, y, w, h, ...(frame ? { frame } : {}) }))
});

/** What's on the plane was moved, resized or put in or out of frames from `before`: its frames
    fitted (./frames.ts), then an undo step, the windows' places with the notes', as the Node
    Editor's moves are. Unless no note and no window's frame changed: where a window alone is
    isn't a step. */
export function arrangeStep(ws: Workspace, name: string, before: Arranged): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	fitFrames(canvas);
	const after = arrangedNow(canvas);
	const frames = (a: Arranged) => JSON.stringify(a.windows.map((w) => w.frame ?? ''));
	if (JSON.stringify(after.notes) === JSON.stringify(before.notes) && frames(after) === frames(before)) return;
	const find = () => layout.workspaces.find((w) => w.id === ws.id);
	const put = (a: Arranged) => {
		const c = find()?.canvas;
		if (!c) return;
		c.notes = structuredClone(a.notes);
		for (const win of c.windows) {
			const p = a.windows.find((x) => x.id === win.id);
			if (!p) continue;
			[win.x, win.y, win.w, win.h] = [p.x, p.y, p.w, p.h];
			if (p.frame) win.frame = p.frame;
			else delete win.frame;
		}
	};
	history.push({ name, undo: () => put(before), redo: () => put(after), where: () => find()?.name });
}
