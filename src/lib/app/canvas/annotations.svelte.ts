/* A canvas's annotations (docs/editors/annotations.md): Blender's Annotate tool on its plane, the
   strokes kept with the canvas in one layer, over its notes and under its windows, each stroke
   drawn or erased an undo step, as a note's change is (./plane-step.svelte.ts). */

import type { Canvas, Workspace } from '../layout.svelte.ts';
import { uid } from '../layout/tree.svelte.ts';
import { plain, planeStep } from './plane-step.svelte.ts';
import { Annotating } from '../annotate/annotating.svelte.ts';
import { strokeBounds, type Stroke } from '../annotate/strokes.ts';
import type { Point } from './view.ts';
import { history } from '../undo.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** The canvas's strokes changed from `before`: an undo step, unless nothing did. */
export function strokeStep(ws: Workspace, name: string, before: Stroke[], deletes = false): void {
	planeStep(ws, 'strokes', name, before, history.into, deletes);
}

/** The plane's right-click › Delete Annotations: every stroke, one step. */
export function clearAnnotations(ws: Workspace): void {
	const canvas = ws.canvas;
	if (!canvas?.strokes?.length) return;
	const before = plain(canvas.strokes);
	canvas.strokes = [];
	strokeStep(ws, t('Delete Annotations'), before, true);
}

/** The rectangles of the canvas's strokes, for Zoom to Fit. */
export const strokeRects = (canvas: Canvas) => (canvas.strokes ?? []).filter((s) => s.points.length).map(strokeBounds);

/** The Annotate tool over a canvas's plane. */
export function canvasAnnotating(o: { ws: () => Workspace; canvas: () => Canvas; el: () => HTMLElement | undefined; scale: () => number; at: (e: { clientX: number; clientY: number }) => Point }): Annotating {
	return new Annotating({
		at: o.at,
		scale: o.scale,
		pen: () => o.canvas().pen ?? {},
		strokes: () => o.canvas().strokes ?? [],
		set: (strokes) => (o.canvas().strokes = strokes),
		snapshot: () => plain(o.canvas().strokes),
		step: (name, before, deletes) => strokeStep(o.ws(), name, before, deletes),
		newId: () => uid('ca'),
		capture: (e) => o.el()?.setPointerCapture(e.pointerId)
	});
}
