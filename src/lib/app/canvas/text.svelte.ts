/* Text on a canvas (docs/editors/window/canvas-items.md#text-on-a-canvas), Miro's text: a note with
   no card, its words any size, for titles over windows. As wide as its words until its side edges
   set a width to wrap them to; its corners scale it, words and all. A text is added once something
   is written in it, as Miro's is: one left empty goes, with no undo step, and one emptied later is
   deleted. */

import type { CanvasNote, Workspace } from '../layout.svelte.ts';
import { uid } from '../layout/tree.svelte.ts';
import { changeNotes, deleteNotes, isText, noteStep, notesNow, setNoteText } from './notes.svelte.ts';
import { toFront } from './order.svelte.ts';
import type { Edge } from './ResizeEdges.svelte';
import type { Point } from './view.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** A new text's font size, in the plane's units: a title over a window or two. */
export const TEXT_SIZE = 36;

/** Size ›, Miro's text sizes grown for titles over windows. Its corners scale it to any other. */
export const TEXT_SIZES = (): { size: number; label: string }[] => [
	{ size: 18, label: t('Small') },
	{ size: TEXT_SIZE, label: t('Medium') },
	{ size: 72, label: t('Large') },
	{ size: 144, label: t('Huge') }
];

/** The least a corner scales a text's words to. */
const TEXT_MIN = 6;
/** The most a text's size is scaled to, as an import keeps it (`engine/jig/sharing/workspaces.py`). */
const TEXT_MAX = 2000;

/** The edges a text is resized by: its sides set its width, its corners scale it. Its height is
    always its words'. */
export const TEXT_EDGES: Edge[] = ['e', 'w', 'ne', 'nw', 'se', 'sw'];

/** The notes before each text added and not yet written in, by its id. */
const fresh = new Map<string, CanvasNote[]>();

/** Add › Text (Shift+T over the empty plane): a text starting where the pointer is, to write in. */
export function addText(ws: Workspace, at: Point): CanvasNote | null {
	const canvas = ws.canvas;
	if (!canvas) return null;
	const before = notesNow(canvas);
	const h = Math.round(TEXT_SIZE * 1.6);
	const note: CanvasNote = { id: uid('cn'), kind: 'text', x: Math.round(at.x), y: Math.round(at.y - h / 2), w: TEXT_SIZE * 2, h, text: '' };
	canvas.notes ??= [];
	canvas.notes.push(note);
	toFront(canvas, note.id);
	fresh.set(note.id, before);
	return canvas.notes.at(-1)!;
}

/** Done writing in a note or a text: a new text is added now, or goes if it's empty; a text
    emptied is deleted. */
export function noteWritten(ws: Workspace, note: CanvasNote, text: string): void {
	const before = fresh.get(note.id);
	const canvas = ws.canvas;
	if (before && canvas) {
		fresh.delete(note.id);
		if (!text.trim()) canvas.notes = (canvas.notes ?? []).filter((n) => n.id !== note.id);
		else {
			note.text = text;
			noteStep(ws, t('Add Text'), before);
		}
	} else if (isText(note) && !text.trim()) deleteNotes(ws, [note.id]);
	else if (note.text !== text) setNoteText(ws, note.id, text);
}

/** Size ›: every selected text's words at a size, a width it was given scaled with them. */
export function setTextSize(ws: Workspace, ids: string[], size: number): void {
	changeNotes(ws, t('Text Size'), (canvas) => {
		for (const n of canvas.notes ?? []) {
			if (!ids.includes(n.id) || !isText(n)) continue;
			if (n.fixed) n.w = Math.round((n.w * size) / (n.size ?? TEXT_SIZE));
			if (size === TEXT_SIZE) delete n.size;
			else n.size = size;
		}
	});
}

/** A text resized from `from` by a drag of `dx` at an edge: a side sets its width, a corner
    scales it, the opposite corner staying put. */
export function scaleText(n: CanvasNote, from: { x: number; y: number; w: number; h: number; size: number }, edge: Edge, dx: number): void {
	const right = edge.includes('e');
	if (edge === 'e' || edge === 'w') {
		const w = Math.max(from.size, from.w + (right ? dx : -dx));
		n.w = Math.round(w);
		n.x = Math.round(right ? from.x : from.x + from.w - w);
		n.fixed = true;
		return;
	}
	const s = Math.min(TEXT_MAX / from.size, Math.max(TEXT_MIN / from.size, (from.w + (right ? dx : -dx)) / from.w));
	const w = from.w * s;
	const h = from.h * s;
	n.size = Math.round(from.size * s * 10) / 10;
	n.w = Math.round(w);
	n.h = Math.round(h);
	n.x = Math.round(right ? from.x : from.x + from.w - w);
	n.y = Math.round(edge.includes('n') ? from.y + from.h - h : from.y);
}

/** A text's measured size, in the plane's units: its height is always its words', and its width
    too until a width is set. Not a step, as a note's growing isn't. */
export function fitText(n: CanvasNote, w: number, h: number): void {
	if (!n.fixed && w && Math.abs(w - n.w) > 1) n.w = Math.ceil(w);
	if (h && Math.abs(h - n.h) > 1) n.h = Math.ceil(h);
}
