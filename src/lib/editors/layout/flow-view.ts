/* A flowing page's view in the Layout Editor
   (docs/editors/layout-editor/web-pages.md#widths-and-zoom): the width it's previewed at, a
   phone's, a tablet's, a desktop's or the area's, and its zoom. View state, the area's, never the
   layout's. No runes or page, tested beside it. */

export type PreviewWidth = 'phone' | 'tablet' | 'desktop';

/** Each width in CSS pixels: a phone's (an iPhone's 390), a tablet's in portrait (an iPad Air's
    820) and a laptop's window (1280). */
export const PREVIEW_WIDTHS: Record<PreviewWidth, number> = { phone: 390, tablet: 820, desktop: 1280 };

export const MIN_ZOOM = 0.1;
export const MAX_ZOOM = 4;
export const ZOOM_STEP = 1.25;

export const clampZoom = (z: number): number => Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z));

/** A width kept in the area as one of the widths, or the area's (null). */
export const previewWidth = (v: unknown): PreviewWidth | null => (typeof v === 'string' && v in PREVIEW_WIDTHS ? (v as PreviewWidth) : null);

/** The zoom it's drawn at: its own, or fitted (null): a width wider than the view fitted into it,
    one that fits, and the area's, at its size. `room` is the view's width, its margins off. */
export function flowZoom(zoom: number | null, width: PreviewWidth | null, room: number): number {
	if (zoom !== null) return clampZoom(zoom);
	if (!width || room <= 0) return 1;
	return clampZoom(Math.min(1, room / PREVIEW_WIDTHS[width]));
}

/** Its width in the page's own pixels: the width's, or the view's at that zoom, as a browser's
    zoom has it: zoomed out, the area's is a wider window. */
export function flowWidth(width: PreviewWidth | null, room: number, z: number): number {
	if (width) return PREVIEW_WIDTHS[width];
	return Math.max(1, Math.floor(room / z));
}

/** The context a sheet gives what it draws: the part of the page in the view, from its `top`
    down `height`, in the page's own pixels (zoom and scroll taken out), for a page's effects to
    fill as it scrolls. CSS's `sticky` reckons in unscaled pixels, so a zoomed sheet can't use it. */
export const FLOW_VIEW = Symbol('flow-view');
export interface FlowView { readonly top: number; readonly height: number }
