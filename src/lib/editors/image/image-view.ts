/* The Image Viewer's view (docs/editors/image-viewer.md#looking-at-an-image), as Blender's Image
   Editor has it: a zoom, and the image's point at the view's centre, in the image's pixels. Home
   is the largest power of two that fits what an overlapping toolbar and sidebar leave, Shift+Home fits exactly, the wheel zooms by 1.25 about
   the pointer, and a pixel is found from a point in the view; an EXR's half floats are read for
   Sample. No runes, so it's tested on its
   own (`image-view.test.ts`). */

import { NO_INSETS, type Insets } from '../../app/region-insets.ts';

export interface Size {
	width: number;
	height: number;
}

export interface View {
	zoom: number;
	/** The image's point at the view's centre, in its pixels from its top left. */
	x: number;
	y: number;
}

export const MIN_ZOOM = 1 / 64;
export const MAX_ZOOM = 256;
/** What a wheel's notch zooms by, as Blender's. */
export const WHEEL_STEP = 1.25;
/** The space Home leaves round the image, a fraction of the view. */
const MARGIN = 0.95;

export const clampZoom = (zoom: number): number => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));

/** The image centred, at `zoom`, in what `inset` leaves of the view: the view's centre is the
    whole body's, so the image's point there is moved by how far the free part's centre is from it. */
function centred(image: Size, zoom: number, inset: Insets): View {
	return { zoom, x: image.width / 2 - (inset.left - inset.right) / 2 / zoom, y: image.height / 2 };
}

/** The zoom that fits the image in what `inset` (an overlapping toolbar and sidebar) leaves of
    the view, less `margin` of it. */
function fitZoom(image: Size, view: Size, inset: Insets, margin: number): number {
	const free = Math.max(1, view.width - inset.left - inset.right);
	return Math.min((free * margin) / image.width, (view.height * margin) / image.height);
}

/** The image centred, in what an overlapping toolbar and sidebar leave, at the zoom that fits it
    (Shift+Home, Blender's View Fit). */
export function fitted(image: Size, view: Size, inset: Insets = NO_INSETS): View {
	return centred(image, clampZoom(fitZoom(image, view, inset, MARGIN)), inset);
}

/** The image centred, in what the toolbar and sidebar leave, at the largest power of two that
    fits it, with no margin kept (Home, Blender's View All). */
export function all(image: Size, view: Size, inset: Insets = NO_INSETS): View {
	const fit = fitZoom(image, view, inset, 1);
	return centred(image, clampZoom(2 ** Math.floor(Math.log2(fit) + 1e-9)), inset);
}

/** The view at another zoom, keeping the image's point under `at` (a point in the view, from
    its top left) where it is; about the centre without one. */
export function zoomed(v: View, zoom: number, view: Size, at?: { x: number; y: number }): View {
	const z = clampZoom(zoom);
	if (!at) return { ...v, zoom: z };
	const dx = at.x - view.width / 2;
	const dy = at.y - view.height / 2;
	// The image's point under `at` before, put back under it after.
	const px = v.x + dx / v.zoom;
	const py = v.y + dy / v.zoom;
	return { zoom: z, x: px - dx / z, y: py - dy / z };
}

/** The view moved by a drag of `dx`, `dy` on screen. */
export const panned = (v: View, dx: number, dy: number): View => ({ ...v, x: v.x - dx / v.zoom, y: v.y - dy / v.zoom });

/** Where the image's top left is drawn in the view, and how big. */
export function placed(v: View, image: Size, view: Size): { left: number; top: number; width: number; height: number } {
	return {
		left: view.width / 2 - v.x * v.zoom,
		top: view.height / 2 - v.y * v.zoom,
		width: image.width * v.zoom,
		height: image.height * v.zoom
	};
}

/** The pixel under a point in the view, from the image's top left, or null off the image. */
export function pixelAt(v: View, image: Size, view: Size, at: { x: number; y: number }): { x: number; y: number } | null {
	const x = Math.floor(v.x + (at.x - view.width / 2) / v.zoom);
	const y = Math.floor(v.y + (at.y - view.height / 2) / v.zoom);
	return x >= 0 && y >= 0 && x < image.width && y < image.height ? { x, y } : null;
}

/** A zoom as Blender's header says it: 1:1, 4:1, 1:8, or a percentage between. */
export function ratio(zoom: number): string {
	if (zoom >= 1 && Number.isInteger(zoom)) return `${zoom}:1`;
	const under = 1 / zoom;
	if (Number.isInteger(Math.round(under * 1000) / 1000) && Math.abs(under - Math.round(under)) < 1e-6) return `1:${Math.round(under)}`;
	return `${Math.round(zoom * 1000) / 10}%`;
}

/** A half float's value, from its sixteen bits. */
export function half(bits: number): number {
	const sign = bits & 0x8000 ? -1 : 1;
	const exp = (bits >> 10) & 0x1f;
	const frac = bits & 0x3ff;
	if (exp === 0) return sign * frac * 2 ** -24;
	if (exp === 31) return frac ? NaN : sign * Infinity;
	return sign * (1 + frac / 1024) * 2 ** (exp - 15);
}
