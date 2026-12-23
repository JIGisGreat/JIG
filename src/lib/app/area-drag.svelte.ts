/* Blender's area corner drag (docs/editors/window/workspaces.md#areas). Drag from an area's corner
   into the area to split it where the pointer is; out over a neighbour to join them (the area
   dragged from takes the neighbour's place); with Ctrl held, over any area to swap the two. On a
   canvas, out onto its empty plane to take the area out into a window of its own. Esc or a
   right-click cancels. The overlay (`AreaDragOverlay.svelte`) draws what will happen. */

import { joinAreas, joinShape, splitArea, swapAreas, type AreaSplit, type JoinTolerance, type Rect } from './layout.svelte.ts';
import { inLayout, isWidgetArea, locate } from './layout/store.svelte.ts';
import { planeAt, type PlaneHost } from './canvas/plane.ts';
import { detachArea } from './canvas/windows.svelte.ts';

export type Corner = 'tl' | 'tr' | 'bl' | 'br';

export interface Box {
	left: number;
	top: number;
	width: number;
	height: number;
}

export type AreaDragMode = 'none' | 'split' | 'join' | 'swap' | 'blocked' | 'detach';

export const areaDrag = $state<{
	active: boolean;
	mode: AreaDragMode;
	source: string;
	corner: Corner;
	/** Split: the direction the two new areas sit in, and the first part's share. */
	dir: AreaSplit['dir'];
	ratio: number;
	/** Join, swap or blocked: the area under the pointer. */
	target: string | null;
	/** Boxes on screen of the source and target, for the overlay. */
	sourceBox: Box | null;
	targetBox: Box | null;
	/** Join: the parts of them that join, the rest trimmed off (layout.svelte.ts#planJoin). */
	keepBox: Box | null;
	takeBox: Box | null;
	/** Detach: where the new window goes on screen, the corner dragged from at the pointer. */
	ghost: Box | null;
}>({
	active: false,
	mode: 'none',
	source: '',
	corner: 'tl',
	dir: 'row',
	ratio: 0.5,
	target: null,
	sourceBox: null,
	targetBox: null,
	keepBox: null,
	takeBox: null,
	ghost: null
});

/** Pixels the pointer must move before anything happens, and the smallest new area. */
const THRESHOLD = 8;
const MIN = 48;
/** Areas whose edges are this close still join (snapped together), like Blender's
    tolerance of about a header's height. */
const JOIN_TOLERANCE = 28;

let tol: JoinTolerance = { x: 0, y: 0 };

let start = { x: 0, y: 0 };
/** Detach: the canvas it goes on. */
let plane: PlaneHost | null = null;
let decided: AreaSplit['dir'] | null = null;

const box = (el: Element): Box => {
	const r = el.getBoundingClientRect();
	return { left: r.left, top: r.top, width: r.width, height: r.height };
};

/** The part `share` of a box. */
const part = (b: Box, share: Rect): Box => ({
	left: b.left + share.x0 * b.width,
	top: b.top + share.y0 * b.height,
	width: (share.x1 - share.x0) * b.width,
	height: (share.y1 - share.y0) * b.height
});

const inside = (b: Box, x: number, y: number) => x >= b.left && x <= b.left + b.width && y >= b.top && y <= b.top + b.height;

/** The area drawn under the point, the one in front where a canvas's windows overlap: the
    layout's, never one embedded in a dashboard's area widget inside it. */
function areaAt(x: number, y: number): { id: string; box: Box } | null {
	let el = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-area]');
	while (el && !inLayout(el.dataset.area)) el = el.parentElement?.closest<HTMLElement>('[data-area]');
	return el ? { id: el.dataset.area!, box: box(el) } : null;
}

/** On a canvas's empty plane, an area that isn't its window's only one goes into a window of its
    own: the same size on screen, the corner dragged from at the pointer. */
function detachTo(x: number, y: number, src: Box): boolean {
	plane = planeAt(x, y);
	const found = locate(areaDrag.source);
	if (!plane || !found?.parent || found.ws.id !== plane.ws.id) return false;
	const { corner } = areaDrag;
	areaDrag.ghost = {
		left: corner.endsWith('l') ? x : x - src.width,
		top: corner.startsWith('t') ? y : y - src.height,
		width: src.width,
		height: src.height
	};
	areaDrag.mode = 'detach';
	return true;
}

export function beginAreaDrag(source: string, corner: Corner, e: PointerEvent): void {
	const el = document.querySelector(`[data-area="${source}"]`);
	if (!el) return;
	start = { x: e.clientX, y: e.clientY };
	decided = null;
	const root = el.closest('[data-area-root]')?.getBoundingClientRect();
	tol = root ? { x: JOIN_TOLERANCE / root.width, y: JOIN_TOLERANCE / root.height } : { x: 0, y: 0 };
	Object.assign(areaDrag, {
		active: true,
		mode: 'none',
		source,
		corner,
		target: null,
		sourceBox: box(el),
		targetBox: null
	});
}

export function moveAreaDrag(e: PointerEvent): void {
	if (!areaDrag.active || !areaDrag.sourceBox) return;
	const { clientX: x, clientY: y } = e;
	const dx = x - start.x;
	const dy = y - start.y;
	const src = areaDrag.sourceBox;
	areaDrag.target = null;
	areaDrag.targetBox = null;
	areaDrag.keepBox = null;
	areaDrag.takeBox = null;
	areaDrag.ghost = null;

	if (Math.hypot(dx, dy) < THRESHOLD) {
		// Back at the corner: start over, so the direction can be chosen again.
		decided = null;
		areaDrag.mode = 'none';
		return;
	}

	if (inside(src, x, y) && !e.ctrlKey) {
		// Into the area: split it. The first clear movement picks the direction.
		decided ??= Math.abs(dx) > Math.abs(dy) ? 'row' : 'column';
		const row = decided === 'row';
		const size = row ? src.width : src.height;
		const at = row ? x - src.left : y - src.top;
		areaDrag.dir = decided;
		areaDrag.ratio = Math.min(size - MIN, Math.max(MIN, at)) / size;
		areaDrag.mode = size >= MIN * 2 ? 'split' : 'blocked';
		return;
	}

	const over = areaAt(x, y);
	if (!over && !e.ctrlKey && detachTo(x, y, src)) return;
	if (!over || over.id === areaDrag.source) {
		areaDrag.mode = 'none';
		return;
	}
	areaDrag.target = over.id;
	areaDrag.targetBox = over.box;
	// A widget on a canvas is its window: nothing joins or swaps with it.
	if (isWidgetArea(over.id)) {
		areaDrag.mode = 'blocked';
		return;
	}
	const shape = e.ctrlKey ? null : joinShape(areaDrag.source, over.id, tol);
	areaDrag.keepBox = shape && part(src, shape.keep);
	areaDrag.takeBox = shape && part(over.box, shape.take);
	areaDrag.mode = e.ctrlKey ? 'swap' : shape ? 'join' : 'blocked';
}

export function endAreaDrag(): void {
	if (!areaDrag.active) return;
	const { mode, source, target, dir, ratio, corner, ghost } = areaDrag;
	const on = plane;
	cancelAreaDrag();
	if (mode === 'split') {
		// The new area is on the corner's side, as the part the pointer drew out.
		const first = dir === 'row' ? corner === 'tl' || corner === 'bl' : corner === 'tl' || corner === 'tr';
		splitArea(source, dir, ratio, first);
	} else if (mode === 'join' && target) joinAreas(source, target, tol);
	else if (mode === 'swap' && target) swapAreas(source, target);
	else if (mode === 'detach' && ghost && on) {
		const at = on.toPlane(ghost.left, ghost.top);
		const k = on.scale();
		detachArea(on.ws, source, { x: at.x, y: at.y, w: ghost.width / k, h: ghost.height / k });
	}
}

export function cancelAreaDrag(): void {
	areaDrag.active = false;
	areaDrag.mode = 'none';
	areaDrag.target = null;
	areaDrag.sourceBox = null;
	areaDrag.targetBox = null;
	areaDrag.keepBox = null;
	areaDrag.takeBox = null;
	areaDrag.ghost = null;
	plane = null;
	decided = null;
}
