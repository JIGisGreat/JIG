/* A canvas's windows (docs/editors/window/canvases.md): adding, raising, closing,
   naming and maximizing them, and opening an editor in a new one, as Open Editors and Show do on
   a canvas; a widget placed as a window; going to one; an area taken out into a window of its own, and one
   window joined to another.
   Moving and resizing them is CanvasWorkspace's, a drag at a time (./arrange.svelte.ts). */

import type { AreaLeaf, AreaTree, Canvas, CanvasWindow, EditorType, Space, Workspace } from '../layout.svelte.ts';
import { EDITORS } from '../editors.ts';
import { areas, layout, locate } from '../layout/store.svelte.ts';
import { area, relabel, split, uid } from '../layout/tree.svelte.ts';
import { closeArea } from '../layout/areas.svelte.ts';
import { interfacePrefs } from '../interface.svelte.ts';
import { besides, type Box } from './guides.ts';
import { joined, type Side } from './dock.ts';
import { BAR, MIN_H, MIN_W, revealRect, type Point } from './view.ts';
import { planeSize, shownSize } from './canvas.svelte.ts';
import { toFront } from './order.svelte.ts';
import { frontWindow } from './stack.ts';
import { findLayout, widgetViewSpace } from '#lib/editors/layout/layouts.svelte.ts';

export { MIN_H, MIN_W } from './view.ts';

/** A new window's size, from Add or Open Editors. */
const NEW_W = 640;
const NEW_H = 440;

/** The space left between a window and one opened beside it. */
const GAP = 32;

/** A window's or a note's box on the plane. */
export const boxOf = (w: { x: number; y: number; w: number; h: number }): Box => ({ x0: w.x, y0: w.y, x1: w.x + w.w, y1: w.y + w.h });

/** The window an area is in, on a canvas. */
export function windowOf(canvas: Canvas, area_id: string | null | undefined): CanvasWindow | undefined {
	return area_id ? canvas.windows.find((w) => areas(w.root).some((a) => a.id === area_id)) : undefined;
}

/** The widget a widget's window shows. */
const shownWidget = (win: CanvasWindow) => (win.widget ? findLayout(widgetViewSpace(areas(win.root)[0]).widget) : undefined);

/** What a window's title bar says: its name, else its widget's, else the editor of its first
    area. */
export function windowTitle(win: CanvasWindow): string {
	return win.name || shownWidget(win)?.name || EDITORS[areas(win.root)[0].type].label;
}

export function windowIcon(win: CanvasWindow): string {
	return shownWidget(win)?.icon || EDITORS[areas(win.root)[0].type].icon;
}

/** Bring a window to the front of the stack, when it's used (./order.svelte.ts). */
export function raiseWindow(canvas: Canvas, id: string): void {
	if (canvas.windows.some((w) => w.id === id)) toFront(canvas, id);
}

/** The window just added, brought to the front. */
function onTop(canvas: Canvas): CanvasWindow {
	const win = canvas.windows.at(-1)!;
	toFront(canvas, win.id);
	return win;
}

/** Close windows, their areas with them: the last too, leaving the plane empty for notes and
    pictures (c858). */
export function closeWindows(ws: Workspace, ids: string[]): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	const gone = new Set(canvas.windows.filter((w) => ids.includes(w.id)).flatMap((w) => areas(w.root).map((a) => a.id)));
	canvas.windows = canvas.windows.filter((w) => !ids.includes(w.id));
	if (canvas.maximized && ids.includes(canvas.maximized)) canvas.maximized = null;
	if (ws.maximized && gone.has(ws.maximized)) ws.maximized = null;
	if (layout.hovered && gone.has(layout.hovered)) layout.hovered = null;
}

export function renameWindow(win: CanvasWindow, name: string): void {
	const trimmed = name.trim();
	if (trimmed) win.name = trimmed;
	else delete win.name;
}

/** Maximize: the window fills the view, the plane kept for Back. */
export function toggleWindowMaximized(canvas: Canvas, id: string): void {
	canvas.maximized = canvas.maximized === id ? null : id;
}

/** A new window of an editor, centred on a point of the plane (Add, where the pointer is), on
    top. */
export function addWindow(canvas: Canvas, type: EditorType, at: Point, spaces: Partial<Record<EditorType, Space>> = {}): CanvasWindow {
	const win: CanvasWindow = { id: uid('cw'), x: Math.round(at.x - NEW_W / 2), y: Math.round(at.y - NEW_H / 2), w: NEW_W, h: NEW_H, root: area(type, spaces) };
	canvas.windows.push(win);
	return onTop(canvas);
}

/** Pan the view to a window, or a note (`bar` false: it has no title bar), when it isn't wholly
    in view, as Show and Open Editors go to what they show. */
export function revealWindow(canvas: Canvas, win: { id: string; x: number; y: number; w: number; h: number }, bar = true): void {
	if (canvas.maximized && canvas.maximized !== win.id) canvas.maximized = null;
	const u = interfacePrefs.ui_scale;
	const s = planeSize();
	canvas.view = revealRect(canvas.view, { w: s.w * u, h: s.h * u }, u, win, bar ? BAR : 0);
}

/** Go to a window (the command palette, an outline double-clicked): brought to the front and
    panned to. */
export function goToWindow(canvas: Canvas, id: string): void {
	const win = canvas.windows.find((w) => w.id === id);
	if (!win) return;
	raiseWindow(canvas, id);
	revealWindow(canvas, win);
}

/** Open Editors and Show on a canvas, for an editor it has no area of: a new window beside the
    one in use (the one under the pointer, else the one on top), panned to. */
export function openInWindow(ws: Workspace, type: EditorType, spaces: Partial<Record<EditorType, Space>> = {}): AreaLeaf | null {
	const canvas = ws.canvas;
	if (!canvas) return null;
	const from = windowOf(canvas, layout.hovered) ?? frontWindow(canvas);
	const at = from
		? besides(boxOf(from), NEW_W, NEW_H, canvas.windows.map(boxOf), GAP)
		: { x: canvas.view.x - NEW_W / 2, y: canvas.view.y - NEW_H / 2 };
	const win = addWindow(canvas, type, { x: at.x + NEW_W / 2, y: at.y + NEW_H / 2 }, spaces);
	revealWindow(canvas, win);
	return areas(win.root)[0];
}

/** A widget's cell on the plane: a column and a row of a dashboard at its defaults (12 columns
    across about 1200 pixels, rows of 64), so it's about the size it's placed at there. */
const WIDGET_COL = 100;
const WIDGET_ROW = 64;

/** A widget placed on the plane (Add › Widget, or dragged from the Resource Manager): a window
    with one Widget area showing it, no header and its bar only while the pointer is over it,
    centred on a point of the plane, on top. */
export function addWidgetWindow(canvas: Canvas, widget: { key: string; w: number; h: number }, at: Point): CanvasWindow {
	const [w, h] = [Math.max(MIN_W, widget.w * WIDGET_COL), Math.max(MIN_H, widget.h * WIDGET_ROW)];
	const root = area('widgetview', { widgetview: { widget: widget.key, values: {}, sidebar: false } });
	canvas.windows.push({ id: uid('cw'), x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2), w, h, root, widget: true });
	return onTop(canvas);
}

/** Add › Workspace: a copy of a tiled workspace's layout (an open one, or a template) as a
    window the size the window shows a workspace, less its title bar, centred on a point of the
    plane, named after it. */
export function addLayoutWindow(canvas: Canvas, from: { name: string; root: AreaTree }, at: Point): CanvasWindow {
	const s = shownSize();
	const [w, h] = [s.w, s.h - BAR];
	const root = relabel(structuredClone($state.snapshot(from.root) as AreaTree));
	canvas.windows.push({ id: uid('cw'), name: from.name, x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2), w, h, root });
	return onTop(canvas);
}

/** An area dragged out of a window onto the plane: it leaves its layout (a neighbour takes its
    space, as Close Area does) for a window of its own at `rect`, on top. Not a window's only
    area: that window is moved by its bar instead. */
export function detachArea(ws: Workspace, id: string, rect: { x: number; y: number; w: number; h: number }): CanvasWindow | null {
	const canvas = ws.canvas;
	const found = locate(id);
	if (!canvas || !found?.parent || found.ws.id !== ws.id || found.node.kind !== 'area') return null;
	const leaf = $state.snapshot(found.node) as AreaLeaf;
	closeArea(id);
	const [w, h] = [Math.max(MIN_W, Math.round(rect.w)), Math.max(MIN_H, Math.round(rect.h))];
	canvas.windows.push({ id: uid('cw'), x: Math.round(rect.x), y: Math.round(rect.y), w, h, root: leaf });
	return onTop(canvas);
}

/** A window moved onto another's edge: its layout goes beside the other's, in one window that
    grows by its size (./dock.ts), and it's gone. The one joined keeps its name and place. */
export function joinWindows(canvas: Canvas, moving: string, target: string, side: Side): void {
	const m = canvas.windows.find((w) => w.id === moving);
	const t = canvas.windows.find((w) => w.id === target);
	if (!m || !t || m === t) return;
	const { box, ratio } = joined(boxOf(t), boxOf(m), side);
	const dir = side === 'e' || side === 'w' ? 'row' : 'column';
	const mine = $state.snapshot(m.root) as AreaTree;
	const theirs = $state.snapshot(t.root) as AreaTree;
	t.root = side === 'w' || side === 'n' ? split(dir, ratio, mine, theirs) : split(dir, ratio, theirs, mine);
	[t.x, t.y, t.w, t.h] = [box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0];
	canvas.windows = canvas.windows.filter((w) => w !== m);
	if (canvas.maximized === moving) canvas.maximized = null;
	raiseWindow(canvas, target);
}
