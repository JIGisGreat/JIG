/* A canvas's notes (docs/editors/window/canvas-items.md#notes-on-a-canvas), Miro's stickies:
   Markdown on a coloured card, in one stack with the windows (./stack.ts); a text
   (./text.svelte.ts) is a note with no card, and a picture (./pictures.svelte.ts) one showing an
   image resource. Adding, writing, colouring and deleting them, each an undo step, as Miro's are:
   what a note says is the user's, unlike where a window is. A step keeps the canvas's notes before
   and after, and finds the canvas again by its workspace's id (./plane-step.svelte.ts). */

import type { Canvas, CanvasNote, Workspace } from '../layout.svelte.ts';
import { uid } from '../layout/tree.svelte.ts';
import { paletteName } from '../appearance.svelte.ts';
import { MARK_COLOURS } from '../mark-colours.ts';
import { history } from '../undo.svelte.ts';
import { plain, planeStep } from './plane-step.svelte.ts';
import type { Point } from './view.ts';
import { revealWindow } from './windows.svelte.ts';
import { toFront } from './order.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** The palettes a note can be; the first is a new note's. */
export const NOTE_COLOURS = MARK_COLOURS;

/** A text's colours: the theme's text colour first, then the palettes. */
export const TEXT_COLOURS = ['default', ...NOTE_COLOURS] as const;

export const isText = (n: Pick<CanvasNote, 'kind'>): boolean => n.kind === 'text';
export const isPicture = (n: Pick<CanvasNote, 'kind'>): boolean => n.kind === 'picture';
export const isFrame = (n: Pick<CanvasNote, 'kind'>): boolean => n.kind === 'frame';

/** A colour's name, in the language shown. */
export const noteColourName = (c: string): string => (c === 'default' ? t('Default') : paletteName(c));

/** A note's colour as CSS, its palette's middle step: the card tints the background with it, and
    a text's words are drawn in it, else in the theme's text colour; a frame's edge, else grey. */
export const noteColour = (n: Pick<CanvasNote, 'colour' | 'kind'>): string => {
	const known = !!n.colour && (NOTE_COLOURS as readonly string[]).includes(n.colour);
	if (!known && isText(n)) return 'var(--colour-text-primary)';
	if (!known && isFrame(n)) return 'var(--colour-text-tertiary)';
	return `var(--primitive-${known ? n.colour : NOTE_COLOURS[0]}-400)`;
};

/** A new note's size, about Miro's sticky's, and the least one is resized to. */
export const NOTE_W = 200;
export const NOTE_H = 160;
export const NOTE_MIN = 64;

/** The canvas's notes as they are, for a step's before. */
export const notesNow = (canvas: Canvas): CanvasNote[] => plain(canvas.notes);

/** The canvas's notes changed from `before`: an undo step, unless nothing did. */
export function noteStep(ws: Workspace, name: string, before: CanvasNote[], into = history.into, deletes = false): void {
	planeStep(ws, 'notes', name, before, into, deletes);
}

/** Change a canvas's notes as one undo step. */
export function changeNotes(ws: Workspace, name: string, run: (canvas: Canvas) => void, deletes = false): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	const before = notesNow(canvas);
	run(canvas);
	noteStep(ws, name, before, history.into, deletes);
}

/** Add › Note (Shift+N over the empty plane): an empty note centred on a point of the plane, on top
    of the others, to write in. */
export function addNote(ws: Workspace, at: Point, colour?: string): CanvasNote | null {
	let made: CanvasNote | null = null;
	changeNotes(ws, t('Add Note'), (canvas) => {
		const note: CanvasNote = { id: uid('cn'), x: Math.round(at.x - NOTE_W / 2), y: Math.round(at.y - NOTE_H / 2), w: NOTE_W, h: NOTE_H, text: '' };
		if (colour && colour !== NOTE_COLOURS[0]) note.colour = colour;
		// Not `(canvas.notes ??= []).push`: that's the array given, not the state it became.
		canvas.notes ??= [];
		canvas.notes.push(note);
		made = canvas.notes.at(-1)!;
		toFront(canvas, note.id);
	});
	return made;
}

export function setNoteText(ws: Workspace, id: string, text: string): void {
	changeNotes(ws, t('Edit Note'), (canvas) => {
		const note = canvas.notes?.find((n) => n.id === id);
		if (note) note.text = text;
	});
}

export function setNoteColour(ws: Workspace, ids: string[], colour: string): void {
	changeNotes(ws, t('Note Colour'), (canvas) => {
		for (const n of canvas.notes ?? []) {
			if (!ids.includes(n.id)) continue;
			// Each kind's first colour is kept as none: a note's yellow, a text's or a frame's Default.
			if (colour === 'default' || colour === (isText(n) || isFrame(n) ? TEXT_COLOURS[0] : NOTE_COLOURS[0])) delete n.colour;
			else n.colour = colour;
		}
	});
}

type Kind = 'note' | 'text' | 'picture' | 'frame';

/** What the selected are, for Delete's label and step: every one a note, a text, a picture or a
    frame, or a mix of them. */
function kindOf(ws: Workspace, ids: string[]): Kind | 'mixed' {
	const kinds = new Set((ws.canvas?.notes ?? []).filter((n) => ids.includes(n.id)).map((n) => n.kind ?? 'note'));
	return kinds.size === 1 ? ([...kinds][0] as Kind) : kinds.size ? 'mixed' : 'note';
}

/** Delete's label in a menu: what's deleted, and how many when there are several. */
export function deleteLabel(ws: Workspace, ids: string[]): string {
	const n = ids.length;
	const kind = kindOf(ws, ids);
	if (n === 1) return kind === 'text' ? t('Delete Text') : kind === 'picture' ? t('Delete Picture') : kind === 'frame' ? t('Delete Frame') : t('Delete Note');
	return kind === 'text' ? t('Delete {n} Texts', { n }) : kind === 'picture' ? t('Delete {n} Pictures', { n }) : kind === 'frame' ? t('Delete {n} Frames', { n })
		: kind === 'mixed' ? t('Delete {n} Items', { n }) : t('Delete {n} Notes', { n });
}

export function deleteNotes(ws: Workspace, ids: string[]): void {
	const kind = kindOf(ws, ids);
	const name = ids.length === 1 ? deleteLabel(ws, ids)
		: kind === 'text' ? t('Delete Texts') : kind === 'picture' ? t('Delete Pictures') : kind === 'frame' ? t('Delete Frames') : kind === 'mixed' ? t('Delete Items') : t('Delete Notes');
	changeNotes(ws, name, (canvas) => {
		canvas.notes = (canvas.notes ?? []).filter((n) => !ids.includes(n.id));
	}, true);
}

/** Bring a note to the front of the stack, when it's used (./order.svelte.ts). Not a step, as a
    window's isn't. */
export function raiseNote(canvas: Canvas, id: string): void {
	if (canvas.notes?.some((n) => n.id === id)) toFront(canvas, id);
}

/** A note's or a text's first line with words, its Markdown's marks taken off, for the command
    palette; empty for a picture, a frame (View › Go to Frame has those) or a note with nothing
    written. */
export function noteTitle(note: Pick<CanvasNote, 'text' | 'kind'>): string {
	if (isPicture(note) || isFrame(note)) return '';
	const line = note.text.split('\n').map((l) => l.trim()).find((l) => /[\p{L}\p{N}]/u.test(l)) ?? '';
	return line
		.replace(/^(#{1,6}\s+|>\s*|[-*+]\s+(\[[ xX]\]\s+)?|\d+[.)]\s+)/, '')
		.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/(\*\*|__|\*|_|~~|`)/g, '')
		.trim()
		.slice(0, 120);
}

/** Go to a note (the command palette): brought to the front and panned to, as a
    window is gone to. */
export function goToNote(canvas: Canvas, id: string): void {
	const note = canvas.notes?.find((n) => n.id === id);
	if (!note) return;
	raiseNote(canvas, id);
	revealWindow(canvas, note, false);
}

/** A note grown past its height by its text keeps the height it needs, so lining up, selecting
    and framing see it whole. Not a step: undoing the text leaves it the height it grew to. */
export function growNote(note: CanvasNote, h: number): void {
	if (h > note.h + 1) note.h = Math.ceil(h);
}
