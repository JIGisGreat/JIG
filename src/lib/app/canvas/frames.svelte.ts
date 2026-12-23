/* Frames on a canvas (docs/editors/window/canvas-items.md#frames-on-a-canvas), the Node Editor's
   frames and Miro's: a named box behind windows, widgets and notes, that keeps what's put in it,
   fits round it and moves it (./frames.ts), and is a bookmark to go to, in View › Go to Frame, the
   sidebar's View tab and so the command palette (30f2). It's kept as a note is (./notes.svelte.ts),
   its text its name, so it selects, lines up, colours, deletes and is undone as one does. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { Canvas, CanvasNote, Workspace } from '../layout.svelte.ts';
import { uid } from '../layout/tree.svelte.ts';
import { changeNotes, isFrame } from './notes.svelte.ts';
import { arrangeStep, arrangedNow } from './plane-step.svelte.ts';
import { around, FRAME_PAD, frameTree, type FrameEntry } from './frames.ts';
import type { Point } from './view.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** An empty frame's size, about a window's and a note's beside it. */
const FRAME_W = 960;
const FRAME_H = 600;

/** A frame's name, "Frame" while it has none. */
export const frameLabel = (f: Pick<CanvasNote, 'text'>): string => f.text.trim() || t('Frame');

const itemsOf = (canvas: Canvas) => [...canvas.windows, ...(canvas.notes ?? [])];

/** The canvas's frames as bookmarks, a tree by which frame each is in. */
export function canvasFrames(canvas: Canvas): FrameEntry[] {
	return frameTree((canvas.notes ?? []).filter(isFrame).map((f) => ({ id: f.id, x: f.x, y: f.y, w: f.w, h: f.h, frame: f.frame, label: frameLabel(f) })));
}

/** The frames with anything in it, which fit round it rather than being sized by hand. */
export const holding = (canvas: Canvas): Set<string> => new Set(itemsOf(canvas).flatMap((x) => (x.frame && x.frame !== x.id ? [x.frame] : [])));

/** Ctrl+J, or Add › Frame: the selected put in a new frame, fitted round them, as the Node
    Editor's are; the new frame is in the one they were all in. With none selected, an empty one
    centred where Add was, to size by hand. Either way one to name. */
export function addFrame(ws: Workspace, at: Point, selected: string[]): CanvasNote | null {
	const canvas = ws.canvas;
	if (!canvas) return null;
	const before = arrangedNow(canvas);
	// What's selected and not in a frame selected with it.
	const top = itemsOf(canvas).filter((x) => selected.includes(x.id) && !(x.frame && selected.includes(x.frame)));
	const parents = new Set(top.map((x) => x.frame));
	const parent = parents.size === 1 ? [...parents][0] : undefined;
	const box = top.length
		? around(top, FRAME_PAD)
		: { x: Math.round(at.x - FRAME_W / 2), y: Math.round(at.y - FRAME_H / 2), w: FRAME_W, h: FRAME_H };
	canvas.notes ??= [];
	canvas.notes.push({ id: uid('cn'), kind: 'frame', ...box, text: '', ...(parent ? { frame: parent } : {}) });
	const made = canvas.notes.at(-1)!;
	for (const x of top) x.frame = made.id;
	arrangeStep(ws, t('Add Frame'), before);
	return made;
}

/** Alt+P, Remove from Frame: the selected taken out of their frames, as the Node Editor's. */
export function removeFromFrames(ws: Workspace, ids: string[]): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	const before = arrangedNow(canvas);
	for (const x of itemsOf(canvas)) if (ids.includes(x.id) && x.frame && !ids.includes(x.frame)) delete x.frame;
	arrangeStep(ws, t('Remove from Frame'), before);
}

/** The right-click's frame commands, the Node Editor's, for every window, note and frame
    selected: Join in New Frame, the new frame given to `joined`, and Remove from Frame. */
export function frameItems(ws: Workspace, ids: string[], joined: (frame: CanvasNote) => void): MenuButtonItem[] {
	const canvas = ws.canvas;
	const frames = new Set((canvas?.notes ?? []).filter(isFrame).map((f) => f.id));
	const any = !!canvas && itemsOf(canvas).some((x) => ids.includes(x.id) && x.frame && frames.has(x.frame) && !ids.includes(x.frame));
	const join = () => {
		const made = addFrame(ws, { x: 0, y: 0 }, ids);
		if (made) joined(made);
	};
	return [
		{ id: 'frame', label: t('Join in New Frame'), icon: 'lucide:frame', keys: t('Ctrl+J', null, 'key'), separator: true, disabled: !ids.length, onclick: join },
		{ id: 'unframe', label: t('Remove from Frame'), keys: t('Alt+P', null, 'key'), disabled: !any, onclick: () => removeFromFrames(ws, ids) }
	];
}

/** A frame's name changed, one line; empty is "Frame". */
export function renameFrame(ws: Workspace, id: string, name: string): void {
	const text = name.replace(/\s+/g, ' ').trim();
	if (ws.canvas?.notes?.find((n) => n.id === id)?.text === text) return;
	changeNotes(ws, t('Rename Frame'), (canvas) => {
		const frame = canvas.notes?.find((n) => n.id === id);
		if (frame) frame.text = text;
	});
}

/** View › Go to Frame's items: every frame by name, a frame in another naming it ("in Inputs"). */
export function goToFrameItems(canvas: Canvas, go: (id: string) => void): MenuButtonItem[] {
	const out: MenuButtonItem[] = [];
	const stack: [FrameEntry, string | undefined][] = canvasFrames(canvas).map((f): [FrameEntry, string | undefined] => [f, undefined]).reverse();
	while (stack.length) {
		const [f, within] = stack.pop()!;
		out.push({ id: `frame:${f.id}`, label: f.label, hint: within && t('in {frame}', { frame: within }), icon: 'lucide:frame', onclick: () => go(f.id) });
		for (const c of [...f.children].reverse()) stack.push([c, f.label]);
	}
	return out;
}
