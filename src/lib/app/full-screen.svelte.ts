/* Blender's Toggle Fullscreen Area (Ctrl+Alt+Space, docs/editors/window/workspaces.md#full-screen):
   one area alone, without the top bar, its header or the status bar, and the browser in full
   screen. Esc, the same keys, the corner's button or leaving the browser's full screen returns.
   It's the session's, never saved with the layout: a browser enters full screen only when the user
   asks. The wall display (`wall/`) shows its dashboard's area so too. */

import { findArea, inLayout, outerArea } from './layout.svelte.ts';

export const fullArea = $state<{ id: string | null }>({ id: null });

/** Whether an area is shown full screen: its header isn't drawn, nor a tab to show it. */
export function isFullScreen(id: string): boolean {
	return fullArea.id === id;
}

/** The area that goes full screen for the one under the pointer: an area widget's dashboard's
    area, since a widget's area isn't drawn without its dashboard. */
export function fullScreenFor(id: string | null | undefined): string | null {
	const outer = outerArea(id);
	return outer && inLayout(outer) ? outer : null;
}

/** Show an area full screen, or return. Called from the key or a click, as the browser's full
    screen needs; a browser that refuses still shows the area alone. */
export function toggleFullScreen(id: string): void {
	if (fullArea.id) return leaveFullScreen();
	if (!findArea(id)) return;
	fullArea.id = id;
	enterBrowserFullScreen();
}

export function leaveFullScreen(): void {
	fullArea.id = null;
	if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
}

/** The browser's full screen, the whole page, where it's allowed. */
export function enterBrowserFullScreen(): void {
	if (document.fullscreenElement || !document.documentElement.requestFullscreen) return;
	void document.documentElement.requestFullscreen().catch(() => undefined);
}

/** Leaving the browser's full screen (its own Esc, F11) returns too. Call from the window's
    `onMount`; gives what stops following. */
export function followFullScreen(): () => void {
	let entered = false;
	const changed = () => {
		if (document.fullscreenElement) entered = true;
		else if (entered) {
			entered = false;
			fullArea.id = null;
		}
	};
	document.addEventListener('fullscreenchange', changed);
	return () => document.removeEventListener('fullscreenchange', changed);
}
