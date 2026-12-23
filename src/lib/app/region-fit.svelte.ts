/* Blender's regions too small to show (docs/editors/window/toolbar-and-sidebar.md): a toolbar or
   sidebar that doesn't fit its area is hidden while it doesn't, and shown again when the area
   grows. Whether it's open (T, N) doesn't change. A sidebar hidden so leaves a hint at the area's
   edge, which (or N) shows it over the body (`sidebarOver`). The toolbar is fitted first, as Blender lays out
   its tool region before its sidebar; the sidebar has what the toolbar leaves. */

import { scaledPx } from './interface.svelte.ts';
import { remPx } from '#lib/utils/rem.ts';

/** What a region must leave the editor's body, in rem. Blender's leaves nothing; ours are lists
    and forms rather than strips of icons, so the body keeps room to be used. */
export const MIN_BODY_REM = 15;

/** Per area, the width its toolbar takes while shown, which the sidebar fits in what's left of. */
export const toolbarTaken = $state<Record<string, number>>({});

/** Per area, whether its sidebar is open but hidden, too wide for it: Preferences then shows a
    model's details in place of the page, as it would in the sidebar. */
export const sidebarHidden = $state<Record<string, boolean>>({});

/** Per area, a sidebar too wide for it shown over the body all the same, by its hint or N, until
    it's closed or fits again: for the session, never saved. */
export const sidebarOver = $state<Record<string, boolean>>({});

/** A region's width in pixels: the user's, or its usual width (`12rem`). */
export function regionPx(own: number | undefined, usual: string): number {
	if (own) return scaledPx(own);
	const n = parseFloat(usual);
	return usual.endsWith('rem') ? n * remPx() : n;
}

/** Whether a region this wide fits in a row with `room` pixels free. Unmeasured, it does. */
export function fits(width: number, room: number): boolean {
	if (!room) return true;
	return width + MIN_BODY_REM * remPx() <= room;
}

/** Follows an element's width (`bind:clientWidth` for an element the component doesn't draw). */
export function watchWidth(el: Element, set: (width: number) => void): () => void {
	const ro = new ResizeObserver(([e]) => set(e.contentRect.width));
	ro.observe(el);
	return () => ro.disconnect();
}
