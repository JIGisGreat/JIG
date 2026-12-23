/* The zoom a canvas draws its windows at, for the editors inside them that work out where the
   pointer is by hand (docs/editors/window/canvases.md).

   A window is drawn with a CSS scale. Clicks land where they should under one, but Svelte Flow
   and xterm.js measure the pointer against what they drew, and a scale they don't know about
   puts them off by its factor (decision 76). So those two undo the scale around themselves
   (`counterScale`) and draw at the zoom instead: the node editor multiplies its own zoom by it,
   the terminal its font size. They follow the zoom once it settles, so a zoom under way only
   rescales what they drew. */

import { getContext, setContext } from 'svelte';

const KEY = Symbol('canvas-zoom');

export interface CanvasZoom {
	/** The canvas's zoom once it has stopped changing; 1 outside a canvas. */
	readonly settled: number;
}

const NONE: CanvasZoom = { settled: 1 };

/** Called by the canvas as it sets up, for everything drawn in its windows. */
export function provideCanvasZoom(zoom: CanvasZoom): void {
	setContext(KEY, zoom);
}

/** The canvas zoom of the window an editor is in. Call while the component sets up. */
export function canvasZoom(): CanvasZoom {
	return getContext<CanvasZoom | undefined>(KEY) ?? NONE;
}

/** The style for an element pinned to its parent's top left that draws itself at zoom `s`: as
    large as its parent at that zoom, then scaled back by it, so the window's scale and this one
    cancel and what's inside is drawn one to one. Nothing outside a canvas. `--canvas-zoom` is the
    zoom, for what in it should be zoomed with the window after all (the node editor's buttons). */
export function counterScale(s: number): string {
	if (s === 1) return '';
	// physical: a transform's origin and the box it scales are the screen's, in any direction.
	return `position: absolute; left: 0; top: 0; right: auto; bottom: auto; width: ${100 * s}%; height: ${100 * s}%; transform: scale(${1 / s}); transform-origin: 0 0; --canvas-zoom: ${s};`;
}
