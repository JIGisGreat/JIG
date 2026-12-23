/* A widget dragged from the Resource Manager onto a canvas's empty plane is placed there, as a
   window of its own centred where it's let go (docs/editors/window/canvases.md). Over a
   window, the drop is its editor's (a Widget area shows the widget). */

import type { Canvas, CanvasWindow } from '../layout.svelte.ts';
import { ASSET_DRAG_TYPE } from '#lib/editors/assets/library.svelte.ts';
import { findLayout, loadLayouts, LAYOUT_PREFIX, placeableLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { addWidgetWindow } from './windows.svelte.ts';
import type { Point } from './view.ts';

interface Host {
	canvas: () => Canvas;
	/** Whether the event is over the empty plane, not a window. */
	onPlane: (target: EventTarget | null) => boolean;
	/** The plane's point under the event. */
	at: (e: DragEvent) => Point;
	added: (win: CanvasWindow) => void;
}

export function widgetDrop(host: Host) {
	// The Add menu lists them too.
	void loadLayouts();

	// What's dragged can't be read until it's dropped, so any resource is taken over the plane
	// and only a widget placed (a Page is refused).
	const over = (e: DragEvent) => {
		if (!e.dataTransfer?.types.includes(ASSET_DRAG_TYPE) || !host.onPlane(e.target)) return;
		e.preventDefault();
		// One the drag allows, or it's refused: a row's allows copy or move, a folder's item only move.
		const allowed = e.dataTransfer.effectAllowed;
		e.dataTransfer.dropEffect = /copy|all|uninitialized/.test(allowed) ? 'copy' : /link/i.test(allowed) ? 'link' : 'move';
	};

	const drop = (e: DragEvent) => {
		const key = e.dataTransfer?.getData(ASSET_DRAG_TYPE);
		if (!key?.startsWith(LAYOUT_PREFIX) || !host.onPlane(e.target)) return;
		e.preventDefault();
		const widget = findLayout(key);
		if (widget && placeableLayout(key)) host.added(addWidgetWindow(host.canvas(), widget, host.at(e)));
	};

	return { over, drop };
}
