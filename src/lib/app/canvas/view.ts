/* A canvas's view (docs/editors/window/canvases.md): where the plane is drawn, zooming
   toward the pointer, and framing its windows. No runes, so `npm run test:editor` tests it.

   The plane's units are pixels at Resolution Scale 1, as windows' rectangles are kept; `u` is
   the scale shown, so a point of the plane is drawn `zoom * u` pixels from the view's middle per
   unit away from it. */

import type { CanvasView } from '../layout.svelte.ts';

/** The zoom's range, as Miro's: far enough out to see a large board, close enough to read. */
export const MIN_ZOOM = 0.05;
export const MAX_ZOOM = 4;

/** The smallest a window is, in the plane's units. */
export const MIN_W = 240;
export const MIN_H = 160;

/** A window's title bar's height on screen at Resolution Scale 1, at any zoom: `--cw-bar`. Views
    that frame windows leave room for it above them. */
export const BAR = 28;

/** Below this zoom, once it settles, windows are drawn as outlines with their titles, their
    editors not drawn, as dashboards nested deep are: too small to work in, and costly by the
    dozen. */
export const OUTLINE_ZOOM = 0.25;

/** How far past the view, as a share of its size on each side, windows are still drawn, so a
    pan doesn't show them arriving. */
export const DRAWN_MARGIN = 0.25;

/** Each zoom step of the buttons, as Miro's. */
export const ZOOM_STEP = 1.25;

export interface Size {
	w: number;
	h: number;
}

export interface Point {
	x: number;
	y: number;
}

export const clampZoom = (zoom: number): number => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));

/** Where the plane's origin is drawn in the view, in pixels from its top left. */
export function origin(view: CanvasView, size: Size, u: number): Point {
	const k = view.zoom * u;
	return { x: size.w / 2 - view.x * k, y: size.h / 2 - view.y * k };
}

/** The plane's point under a point of the view. */
export function toPlane(view: CanvasView, size: Size, u: number, at: Point): Point {
	const k = view.zoom * u;
	return { x: view.x + (at.x - size.w / 2) / k, y: view.y + (at.y - size.h / 2) / k };
}

/** The view at another zoom, keeping the plane's point under `at` where it is. */
export function zoomAt(view: CanvasView, size: Size, u: number, at: Point, zoom: number): CanvasView {
	const z = clampZoom(zoom);
	const p = toPlane(view, size, u, at);
	const k = z * u;
	return { x: p.x - (at.x - size.w / 2) / k, y: p.y - (at.y - size.h / 2) / k, zoom: z };
}

/** The view moved by pixels on screen, as a drag pans it. */
export function panBy(view: CanvasView, u: number, dx: number, dy: number): CanvasView {
	const k = view.zoom * u;
	return { x: view.x - dx / k, y: view.y - dy / k, zoom: view.zoom };
}

/** The wheel's turn as a zoom factor: a notch of a mouse is about a step, a trackpad's pinch
    finer (`deltaMode` 1 is lines, as Firefox gives a mouse's wheel). */
export function wheelFactor(deltaY: number, deltaMode: number): number {
	const px = deltaMode === 1 ? deltaY * 33 : deltaMode === 2 ? deltaY * 800 : deltaY;
	return Math.exp(-Math.max(-300, Math.min(300, px)) * 0.002);
}

/** Whether a wheel event over empty space is a trackpad's two-finger scroll, which pans, rather
    than a mouse's wheel, which zooms, as Miro tells them apart: a trackpad scrolls sideways
    too, and in small, uneven steps of pixels. */
export function isTrackpadScroll(e: { deltaX: number; deltaY: number; deltaMode: number }): boolean {
	if (e.deltaMode !== 0) return false;
	if (e.deltaX !== 0) return true;
	return !Number.isInteger(e.deltaY) || Math.abs(e.deltaY) < 16;
}

/** The zoom that fits a rectangle of the plane and the title bar `bar` high above it in the
    view, with a margin, and the view centred on both at it. */
function framing(r: { x: number; y: number; w: number; h: number }, size: Size, u: number, most: number, bar = BAR): CanvasView {
	const margin = 0.92;
	const zoom = clampZoom(Math.min(most, (margin * size.w) / (r.w * u), (margin * size.h - bar * u) / (r.h * u)));
	return { x: r.x + r.w / 2, y: r.y + r.h / 2 - bar / (2 * zoom), zoom };
}

/** The view that shows every window (and note), with a margin, no closer than 100%: Zoom to
    Fit. */
export function fitWindows(windows: { x: number; y: number; w: number; h: number }[], size: Size, u: number): CanvasView {
	if (!windows.length || !size.w || !size.h) return { x: 0, y: 0, zoom: 1 };
	const x0 = Math.min(...windows.map((w) => w.x));
	const y0 = Math.min(...windows.map((w) => w.y));
	const x1 = Math.max(...windows.map((w) => w.x + w.w));
	const y1 = Math.max(...windows.map((w) => w.y + w.h));
	return framing({ x: x0, y: y0, w: x1 - x0, h: y1 - y0 }, size, u, 1);
}

/** The dot grid's spacing on screen: a plane's spacing of 24 units, coarser by fours as it zooms
    out, so dots are never closer than 12 pixels. */
export function gridGap(zoom: number, u: number): number {
	let gap = 24 * zoom * u;
	while (gap < 12) gap *= 4;
	return gap;
}

export interface Rect {
	x0: number;
	y0: number;
	x1: number;
	y1: number;
}

/** The rectangle of the plane in view, grown by `margin` of its size on each side. */
export function shownRect(view: CanvasView, size: Size, u: number, margin = 0): Rect {
	const k = view.zoom * u;
	const hw = (size.w / (2 * k)) * (1 + 2 * margin);
	const hh = (size.h / (2 * k)) * (1 + 2 * margin);
	return { x0: view.x - hw, y0: view.y - hh, x1: view.x + hw, y1: view.y + hh };
}

/** Whether a window, its title bar included, meets a rectangle of the plane. */
export function meets(r: Rect, win: { x: number; y: number; w: number; h: number }, zoom: number): boolean {
	return win.x < r.x1 && win.x + win.w > r.x0 && win.y - BAR / zoom < r.y1 && win.y + win.h > r.y0;
}

/** The view showing a rectangle of the plane: as it is when the rectangle is in view already,
    else centred on it and its title bar (`bar` high; a note has none), zoomed out as far as they
    need to fit (Show and Open Editors, going to a window). Zoomed out past OUTLINE_ZOOM, where it
    would be an outline, it's zoomed in to it, up to 100%. */
export function revealRect(view: CanvasView, size: Size, u: number, r: { x: number; y: number; w: number; h: number }, bar = BAR): CanvasView {
	const k = view.zoom * u;
	const at = origin(view, size, u);
	const x0 = at.x + r.x * k;
	const y0 = at.y + r.y * k;
	const outlined = view.zoom < OUTLINE_ZOOM;
	if (!outlined && x0 >= 0 && y0 - bar * u >= 0 && x0 + r.w * k <= size.w && y0 + r.h * k <= size.h) return view;
	return framing(r, size, u, outlined ? 1 : view.zoom, bar);
}
