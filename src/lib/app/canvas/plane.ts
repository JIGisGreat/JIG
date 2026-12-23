/* The canvas shown, for drags that start elsewhere and end on its empty plane: an area's corner
   dragged out of a window (../area-drag.svelte.ts) becomes a window where it's let go. Only the
   active workspace is drawn, so there's one at a time. */

import type { Workspace } from '../layout.svelte.ts';
import type { Point } from './view.ts';

export interface PlaneHost {
	ws: Workspace;
	el: HTMLElement;
	/** Screen pixels per unit of the plane: the zoom times the Resolution Scale. */
	scale: () => number;
	/** The plane's point under a point of the page. */
	toPlane: (x: number, y: number) => Point;
}

let shown: PlaneHost | null = null;

/** CanvasWorkspace, while it's drawn; the function it returns takes it away. */
export function providePlane(host: PlaneHost): () => void {
	shown = host;
	return () => {
		if (shown === host) shown = null;
	};
}

/** The canvas whose empty plane is under a point of the page (not a window, its bar or edges, a
    note, or the zoom buttons), if one is. */
export function planeAt(x: number, y: number): PlaneHost | null {
	if (!shown) return null;
	const hit = document.elementFromPoint(x, y);
	if (!hit || !shown.el.contains(hit) || hit.closest('[data-canvas-window], [data-canvas-note], .win-chrome')) return null;
	return shown;
}
