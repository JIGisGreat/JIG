/* Canvas workspaces (docs/editors/window/canvases.md): windows on a plane, panned and
   zoomed as Miro's board is. Making one, turning a tiled workspace into one, and its view. */

import type { AreaLeaf, Canvas, CanvasView, CanvasWindow, Space } from '../layout.svelte.ts';
import { space } from '../layout.svelte.ts';
import { layout } from '../layout/store.svelte.ts';
import { area, uid } from '../layout/tree.svelte.ts';
import { insert, uniqueName } from '../layout/workspaces.svelte.ts';
import { interfacePrefs, regionsForType } from '../interface.svelte.ts';
import { BAR, MIN_H, MIN_W } from './view.ts';
import { newName } from '#lib/i18n/i18n.svelte.ts';

/** The size of the workspace's space in the window, in pixels at Resolution Scale 1: a tiled
    layout turned into a window keeps the size it had. */
export function shownSize(): { w: number; h: number } {
	const r = document.querySelector('.win-main')?.getBoundingClientRect();
	const u = interfacePrefs.ui_scale;
	return r?.width ? { w: Math.round(r.width / u), h: Math.round(r.height / u) } : { w: 1280, h: 720 };
}

/** The canvas's header, `--window-header-height` (1.75rem) at Resolution Scale 1. */
const HEADER = 28;

/** The canvas's toolbar, 13rem with its border, at Resolution Scale 1 (`CanvasChrome`), the width a new canvas area starts with. */
export const TOOLBAR_REM = 13;
const TOOLBAR = TOOLBAR_REM * 16;

/** The size of a canvas's plane, in pixels at Resolution Scale 1: the one shown, or what one
    would have, the workspace's space less the canvas's header and its toolbar, which is open at
    first and takes room unless it overlaps. */
export function planeSize(): { w: number; h: number } {
	const r = document.querySelector('.cw')?.getBoundingClientRect();
	const u = interfacePrefs.ui_scale;
	if (r?.width) return { w: Math.round(r.width / u), h: Math.round(r.height / u) };
	const s = shownSize();
	return { w: s.w - (regionsForType('canvas').overlap ? 0 : TOOLBAR), h: s.h - HEADER };
}

/** A window of the plane holding a tiled layout, with its top left at the plane's origin. */
function newWindow(root: CanvasWindow['root'], size: { w: number; h: number }): CanvasWindow {
	return { id: uid('cw'), x: 0, y: 0, w: size.w, h: size.h, root };
}

/** Add Workspace › Canvas: an empty plane, its toolbar open for what to add, as Miro's new
    board is (c858). */
export function addCanvasWorkspace(): void {
	const own = area('canvas', { canvas: { toolbar: true, sidebar: false } as CanvasSpace });
	insert({ id: uid('w'), name: uniqueName(newName('Canvas')), icon: 'lucide:frame', canvas: { windows: [], view: { x: 0, y: 0, zoom: 1 }, area: own } });
}

/** The plane left round a converted workspace's window, at Resolution Scale 1, so it's seen to be
    a window on a canvas. */
const MARGIN = 100;

/** Convert to Canvas: the workspace's layout becomes one window of a new plane, the room the
    plane has less its title bar, which goes above it, and a margin, so it's seen to be a window
    now, though never smaller than a window can be. A canvas isn't turned back. Home can't be. */
export function convertToCanvas(id: string): void {
	const ws = layout.workspaces.find((w) => w.id === id);
	if (!ws || ws.home || ws.canvas || !ws.root) return;
	const size = planeSize();
	const win = newWindow(ws.root, { w: Math.max(MIN_W, size.w - 2 * MARGIN), h: Math.max(MIN_H, size.h - BAR - 2 * MARGIN) });
	ws.maximized = null;
	ws.canvas = { windows: [win], view: { x: win.w / 2, y: (win.h - BAR) / 2, zoom: 1 }, area: area('canvas') };
	delete ws.root;
}

/** Keep the view a canvas shows, once a pan or zoom settles, to be saved with the layout. */
export function setCanvasView(canvas: Canvas, view: CanvasView): void {
	canvas.view = view;
}

/** The canvas's own area (docs/editors/window/canvases.md#the-canvass-header): its header, Editor
    Settings and view options, made the first time for a canvas from before it had one. Call while
    it sets up, not while rendering. */
export function canvasArea(canvas: Canvas): AreaLeaf {
	canvas.area ??= area('canvas');
	return canvas.area;
}

/** The canvas area's state (docs/editors/window/canvases.md#the-canvass-toolbar-and-sidebar):
    whether its toolbar and sidebar are open, and the toolbar's folded sections. */
export interface CanvasSpace extends Space {
	toolbar: boolean;
	sidebar: boolean;
	closed?: Record<string, boolean>;
}

export const canvasSpace = (leaf: AreaLeaf): CanvasSpace => space<CanvasSpace>(leaf, 'canvas', () => ({ toolbar: true, sidebar: false }));
