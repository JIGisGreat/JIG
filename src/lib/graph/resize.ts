/* Widening a node from a side edge, as in Blender
   (docs/editors/node-editor/nodes-and-links.md#nodes): the height stays automatic, the width is
   kept in `ui.width`, and dragging the left edge keeps the right one where it is. Only the node
   dragged changes, and the drag is one undo step (a button is held). */

import type { GraphEditor } from './editor.svelte.ts';

/** Starts a resize from a press on one of node `id`'s edge strips. */
export function resizeNode(editor: GraphEditor, id: string, side: 'left' | 'right', e: PointerEvent): void {
	const strip = e.currentTarget as HTMLElement;
	const el = strip.closest<HTMLElement>('.gn');
	const node = editor.node(id);
	if (e.button !== 0 || editor.readonly || !el || !node) return;
	e.stopPropagation();
	e.preventDefault();

	// The node's CSS holds its limits: its type's width at least, three times that at most.
	const style = getComputedStyle(el);
	const min = parseFloat(style.minWidth);
	const max = parseFloat(style.maxWidth);
	const from = el.offsetWidth;
	const scale = el.getBoundingClientRect().width / from || 1;
	const x0 = e.clientX;
	const left = node.position.x;

	const move = (m: PointerEvent) => {
		const by = (m.clientX - x0) / scale;
		const width = Math.round(Math.min(max, Math.max(min, from + (side === 'right' ? by : -by))));
		editor.resizeNode(id, width > min ? width : undefined, side === 'left' ? left + from - width : undefined);
	};
	const end = () => {
		strip.removeEventListener('pointermove', move);
		strip.removeEventListener('pointerup', end);
		strip.removeEventListener('pointercancel', end);
	};
	strip.setPointerCapture(e.pointerId);
	strip.addEventListener('pointermove', move);
	strip.addEventListener('pointerup', end);
	strip.addEventListener('pointercancel', end);
}
