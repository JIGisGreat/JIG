/* Blender's Annotate tool on the node editor's canvas (docs/editors/annotations.md#in-the-node-editor):
   strokes kept in the group shown, in the document's units so the Resolution Scale doesn't move
   them, drawn over the nodes. A stroke is an edit to the group as a move is, so the workflow makes
   the undo step and names it (`workflow/steps.ts`); in a linked group or a locked workflow nothing
   is drawn. The pen is the area's. */

import { Annotating } from '#lib/app/annotate/annotating.svelte.ts';
import { uid } from '../convert.svelte.ts';
import type { Canvas } from './placing.ts';

/** What keeps a press where the tool would take it: a node's controls and sockets, and the
    canvas's own panels (the zoom buttons, the minimap). */
const KEEP = 'input, textarea, select, button, [contenteditable], .nodrag, .svelte-flow__handle, .svelte-flow__panel';

/** Whether a press on `target` may draw: anywhere on the canvas, over the nodes too as in
    Blender, but their controls, in a group that can be changed. */
export function drawable(c: Canvas, target: EventTarget | null): boolean {
	return !c.editor.readonly && target instanceof Element && !target.closest(KEEP);
}

/** The Annotate tool over an area's canvas. */
export function nodeAnnotating(c: Canvas): Annotating {
	const k = () => c.wf.doc.scale;
	return new Annotating({
		at: (e) => {
			const p = c.flow.screenToFlowPosition({ x: e.clientX, y: e.clientY }, { snapToGrid: false });
			return { x: p.x / k(), y: p.y / k() };
		},
		scale: () => c.flow.getViewport().zoom * k(),
		pen: () => c.space.pen ?? {},
		strokes: () => c.editor.annotations,
		set: (strokes) => (c.editor.annotations = strokes),
		snapshot: () => c.editor.annotations,
		// The workflow makes the step once the edit settles.
		step: () => {},
		newId: () => uid('an'),
		capture: (e) => c.root()?.setPointerCapture(e.pointerId)
	});
}
