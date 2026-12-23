/* Arranging a canvas's windows and notes (docs/editors/window/canvases.md), a drag at a
   time: selecting them (a click, Shift, a box from empty space), moving the selected together by
   a window's title bar or a note, and resizing one by its edges, lined up with the others as
   Miro's guides do. One window moved with the pointer near another's edge joins it when let go
   (./dock.ts). A frame moved takes what's in it, and what's let go inside a frame joins it
   (./frames.ts); a box selects a frame only when it's wholly inside. The canvas sends it the
   pointer while one of its drags is under way. A move or resize that changes a note or a frame
   is an undo step, the windows' places with it (./plane-step.svelte.ts); one of windows alone
   isn't. */

import type { Canvas, CanvasNote, CanvasWindow, Workspace } from '../layout.svelte.ts';
import { guidesFor, linesOf, snap, type Box, type Guide, type Lines } from './guides.ts';
import { boxOf, joinWindows, MIN_H, MIN_W } from './windows.svelte.ts';
import { stackOf } from './stack.ts';
import { dockSide, joined, type Side } from './dock.ts';
import { interfacePrefs } from '../interface.svelte.ts';
import type { Edge } from './ResizeEdges.svelte';
import { BAR, type Point } from './view.ts';
import { isFrame, isPicture, isText, NOTE_MIN } from './notes.svelte.ts';
import { joins, within, withContents } from './frames.ts';
import { arrangedNow, arrangeStep, type Arranged } from './plane-step.svelte.ts';
import { scalePicture } from './pictures.svelte.ts';
import { scaleText, TEXT_SIZE } from './text.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** What's arranged on the plane: a window, or a note. */
export type Item = CanvasWindow | CanvasNote;

const isWindow = (item: Item): item is CanvasWindow => 'root' in item;

/** How close on screen an edge comes before it snaps, and a drag goes before it moves. */
const SNAP_PX = 6;
const DRAG_PX = 3;
/** How near on screen the pointer comes to another window's edge before a window joins it. */
const DOCK_PX = 32;
/** How long it stays there before the join is offered. */
const DOCK_MS = 350;

type Drag =
	| { kind: 'move'; pointer: number; start: Point; from: Map<string, Point>; moved: boolean; before: Arranged }
	| { kind: 'resize'; pointer: number; start: Point; item: Item; edge: Edge; from: { x: number; y: number; w: number; h: number; size: number }; before: Arranged }
	| { kind: 'box'; pointer: number; start: Point; kept: string[] };

export interface ArrangeHost {
	canvas: () => Canvas;
	el: () => HTMLElement | undefined;
	/** Screen pixels per unit of the plane: the zoom times the Resolution Scale. */
	scale: () => number;
	/** Where the plane's origin is drawn, in the canvas's pixels. */
	origin: () => Point;
	/** A point of the page in the canvas's pixels. */
	local: (e: { clientX: number; clientY: number }) => Point;
	/** The workspace, for the undo step a move or a resize makes. */
	ws: () => Workspace;
}

const union = (boxes: Box[]): Box => ({
	x0: Math.min(...boxes.map((b) => b.x0)),
	y0: Math.min(...boxes.map((b) => b.y0)),
	x1: Math.max(...boxes.map((b) => b.x1)),
	y1: Math.max(...boxes.map((b) => b.y1))
});

export class Arrange {
	/** The selected windows and notes, by id. Not kept with the layout, as Miro's selection isn't. */
	selected = $state<string[]>([]);
	/** The guides shown while lined up, in the plane's units. */
	guides = $state<Guide[]>([]);
	/** The selection box, in the canvas's pixels. */
	box = $state<Box | null>(null);
	/** The window being moved and the one it joins when let go, at which edge. */
	dock = $state<{ moving: string; target: string; side: Side } | null>(null);

	#drag: Drag | null = null;
	#pending: { target: string; side: Side } | null = null;
	#timer: ReturnType<typeof setTimeout> | undefined;
	#host: ArrangeHost;

	constructor(host: ArrangeHost) {
		this.#host = host;
	}

	/** Where a window moved onto another's edge goes, and the window they make. */
	get docked(): ReturnType<typeof joined> | null {
		const d = this.dock;
		const wins = this.#host.canvas().windows;
		const target = d && wins.find((win) => win.id === d.target);
		const moving = d && wins.find((win) => win.id === d.moving);
		return d && target && moving ? joined(boxOf(target), boxOf(moving), d.side) : null;
	}

	get active(): boolean {
		return !!this.#drag;
	}

	#capture(e: PointerEvent) {
		e.preventDefault();
		e.stopPropagation();
		this.#host.el()?.setPointerCapture(e.pointerId);
	}

	/** Every window and note. */
	#items(): Item[] {
		const c = this.#host.canvas();
		return [...c.windows, ...(c.notes ?? [])];
	}

	#frames(): CanvasNote[] {
		return (this.#host.canvas().notes ?? []).filter(isFrame);
	}

	/** Select All, None or Invert, over every window and note, as the Node Editor's. */
	select(how: 'all' | 'none' | 'invert'): void {
		const ids = this.#items().map((w) => w.id);
		this.selected = how === 'all' ? ids : how === 'none' ? [] : ids.filter((id) => !this.selected.includes(id));
	}

	/** What's lined up with: everything but what's moving. */
	#others(moving: { has: (id: string) => boolean } = new Set(this.selected)): Box[] {
		return this.#items().filter((w) => !moving.has(w.id)).map(boxOf);
	}

	/** A press on a window's title bar or on a note: select it (Shift adds or takes it away), then
	    move everything selected with the pointer. */
	startMove(e: PointerEvent, win: Item): void {
		if (e.button !== 0) return;
		if (e.shiftKey) {
			e.preventDefault();
			this.selected = this.selected.includes(win.id) ? this.selected.filter((id) => id !== win.id) : [...this.selected, win.id];
			return;
		}
		if (!this.selected.includes(win.id)) this.selected = [win.id];
		// A frame takes what's in it.
		const items = this.#items();
		const moving = withContents(this.selected, items, this.#frames());
		const from = new Map(items.filter((w) => moving.has(w.id)).map((w) => [w.id, { x: w.x, y: w.y }]));
		this.#capture(e);
		this.#drag = { kind: 'move', pointer: e.pointerId, start: { x: e.clientX, y: e.clientY }, from, moved: false, before: arrangedNow(this.#host.canvas()) };
	}

	/** A press on a window's or a note's edge or corner: resize it. */
	startResize(e: PointerEvent, item: Item, edge: Edge): void {
		if (e.button !== 0) return;
		this.selected = [item.id];
		this.#capture(e);
		const from = { x: item.x, y: item.y, w: item.w, h: item.h, size: isWindow(item) ? 0 : (item.size ?? TEXT_SIZE) };
		this.#drag = { kind: 'resize', pointer: e.pointerId, start: { x: e.clientX, y: e.clientY }, item, edge, from, before: arrangedNow(this.#host.canvas()) };
	}

	/** A press on empty space: a box that selects the windows and notes it touches, added to those
	    selected with Shift. A click alone clears the selection. */
	startBox(e: PointerEvent): void {
		this.#capture(e);
		this.#drag = { kind: 'box', pointer: e.pointerId, start: this.#host.local(e), kept: e.shiftKey ? [...this.selected] : [] };
	}

	/** The pointer moved; true if a drag of this took it. */
	move(e: PointerEvent): boolean {
		const d = this.#drag;
		if (!d || e.pointerId !== d.pointer) return false;
		if (d.kind === 'box') this.#box(d, this.#host.local(e));
		else {
			const k = this.#host.scale();
			const dx = (e.clientX - d.start.x) / k;
			const dy = (e.clientY - d.start.y) / k;
			const tol = e.ctrlKey || e.metaKey ? 0 : SNAP_PX / k;
			if (d.kind === 'move') this.#move(d, dx, dy, tol, Math.hypot(e.clientX - d.start.x, e.clientY - d.start.y), this.#plane(e));
			else this.#resize(d, dx, dy, tol);
		}
		return true;
	}

	/** The plane's point under the pointer. */
	#plane(e: PointerEvent): Point {
		const at = this.#host.local(e);
		const o = this.#host.origin();
		const k = this.#host.scale();
		return { x: (at.x - o.x) / k, y: (at.y - o.y) / k };
	}

	/** One window moved, with the pointer near the edge of another (its title bar counts as its
	    top), the one in front: they join there. Not with Ctrl, which lets it lie over others. */
	#docking(d: Extract<Drag, { kind: 'move' }>, p: Point, ctrl: boolean): { target: string; side: Side } | null {
		const wins = this.#host.canvas().windows;
		// A widget is a window of its own: it neither joins another nor is joined. A note joins
		// nothing.
		if (ctrl || d.from.size !== 1 || !wins.some((w) => !w.widget && d.from.has(w.id))) return null;
		const k = this.#host.scale();
		const bar = (BAR * interfacePrefs.ui_scale) / k;
		// Front first, by the stack.
		const byId = new Map(wins.filter((w) => !d.from.has(w.id)).map((w) => [w.id, w]));
		const others = stackOf(this.#host.canvas()).reverse().flatMap((id) => byId.get(id) ?? []);
		for (const w of others) {
			const b = boxOf(w);
			if (p.x < b.x0 || p.x > b.x1 || p.y < b.y0 - bar || p.y > b.y1) continue;
			if (w.widget) return null;
			// Over its bar is at its top edge.
			const side = dockSide(b, { x: p.x, y: Math.max(p.y, b.y0) }, DOCK_PX / k);
			return side ? { target: w.id, side } : null;
		}
		return null;
	}

	/** A join is offered once the pointer has stayed at the same edge a moment, so a window
	    passing over another's edge on its way somewhere doesn't join it. */
	#hold(d: Drag, moving: string, want: { target: string; side: Side } | null) {
		const same = (a: { target: string; side: Side } | null) => !!a && !!want && a.target === want.target && a.side === want.side;
		if (same(this.dock)) return;
		this.dock = null;
		if (same(this.#pending)) return;
		clearTimeout(this.#timer);
		this.#pending = want;
		if (want) this.#timer = setTimeout(() => {
			if (this.#drag !== d) return;
			this.dock = { moving, ...want };
			this.guides = [];
		}, DOCK_MS);
	}

	#move(d: Extract<Drag, { kind: 'move' }>, dx: number, dy: number, tol: number, px: number, p: Point) {
		if (!d.moved && px < DRAG_PX) return;
		d.moved = true;
		const wins = this.#items().filter((w) => d.from.has(w.id));
		if (!wins.length) return;
		this.#hold(d, wins[0].id, this.#docking(d, p, !tol));
		if (this.dock) {
			for (const w of wins) [w.x, w.y] = [Math.round(d.from.get(w.id)!.x + dx), Math.round(d.from.get(w.id)!.y + dy)];
			this.guides = [];
			return;
		}
		const before = union(wins.map((w) => {
			const p = d.from.get(w.id)!;
			return { x0: p.x, y0: p.y, x1: p.x + w.w, y1: p.y + w.h };
		}));
		const moved = { x0: before.x0 + dx, y0: before.y0 + dy, x1: before.x1 + dx, y1: before.y1 + dy };
		const others = this.#others(d.from);
		const s = snap(linesOf(moved), others, tol);
		for (const w of wins) {
			w.x = Math.round(d.from.get(w.id)!.x + dx + s.dx);
			w.y = Math.round(d.from.get(w.id)!.y + dy + s.dy);
		}
		const box = union(wins.map(boxOf));
		this.guides = tol ? guidesFor(box, linesOf(box), others) : [];
	}

	#resize(d: Extract<Drag, { kind: 'resize' }>, dx: number, dy: number, tol: number) {
		const f = d.from;
		let x0 = f.x, y0 = f.y, x1 = f.x + f.w, y1 = f.y + f.h;
		const e = d.edge;
		if (!isWindow(d.item) && isText(d.item)) {
			scaleText(d.item, f, e, dx);
			this.guides = [];
			return;
		}
		if (!isWindow(d.item) && isPicture(d.item)) {
			scalePicture(d.item, f, e, dx, dy);
			this.guides = [];
			return;
		}
		const [mw, mh] = isWindow(d.item) ? [MIN_W, MIN_H] : [NOTE_MIN, NOTE_MIN];
		if (e.includes('w')) x0 = Math.min(x1 - mw, x0 + dx);
		if (e.includes('e')) x1 = Math.max(x0 + mw, x1 + dx);
		if (e.includes('n')) y0 = Math.min(y1 - mh, y0 + dy);
		if (e.includes('s')) y1 = Math.max(y0 + mh, y1 + dy);
		const lines: Lines = { x: e.includes('w') ? [x0] : e.includes('e') ? [x1] : [], y: e.includes('n') ? [y0] : e.includes('s') ? [y1] : [] };
		const others = this.#others();
		const s = snap(lines, others, tol);
		if (e.includes('w')) x0 = Math.min(x1 - mw, x0 + s.dx);
		if (e.includes('e')) x1 = Math.max(x0 + mw, x1 + s.dx);
		if (e.includes('n')) y0 = Math.min(y1 - mh, y0 + s.dy);
		if (e.includes('s')) y1 = Math.max(y0 + mh, y1 + s.dy);
		const w = d.item;
		[w.x, w.y, w.w, w.h] = [Math.round(x0), Math.round(y0), Math.round(x1 - x0), Math.round(y1 - y0)];
		const box = boxOf(w);
		const moved: Lines = { x: lines.x.length ? [e.includes('w') ? box.x0 : box.x1] : [], y: lines.y.length ? [e.includes('n') ? box.y0 : box.y1] : [] };
		this.guides = tol ? guidesFor(box, moved, others) : [];
	}

	#box(d: Extract<Drag, { kind: 'box' }>, at: Point) {
		if (!this.box && Math.hypot(at.x - d.start.x, at.y - d.start.y) < DRAG_PX) return;
		const box = { x0: Math.min(d.start.x, at.x), y0: Math.min(d.start.y, at.y), x1: Math.max(d.start.x, at.x), y1: Math.max(d.start.y, at.y) };
		this.box = box;
		const k = this.#host.scale();
		const o = this.#host.origin();
		const plane = { id: '', x: (box.x0 - o.x) / k, y: (box.y0 - o.y) / k, w: (box.x1 - box.x0) / k, h: (box.y1 - box.y0) / k };
		const touched = this.#items().filter((w) => {
			if (!isWindow(w) && isFrame(w)) return within(w, plane);
			const x0 = o.x + w.x * k, y0 = o.y + w.y * k;
			return x0 < box.x1 && box.x0 < x0 + w.w * k && y0 < box.y1 && box.y0 < y0 + w.h * k;
		});
		this.selected = [...new Set([...d.kept, ...touched.map((w) => w.id)])];
	}

	/** The pointer was let go; true if a drag of this took it. */
	up(e: PointerEvent): boolean {
		const d = this.#drag;
		if (!d || e.pointerId !== d.pointer) return false;
		if (d.kind === 'box' && !this.box) this.selected = d.kept;
		const dock = this.dock;
		if (d.kind === 'move' && dock) {
			joinWindows(this.#host.canvas(), dock.moving, dock.target, dock.side);
			this.selected = [dock.target];
		}
		else if (d.kind === 'move' && d.moved) {
			// Let go inside a frame, it joins it.
			const moved = this.#items().filter((x) => d.from.has(x.id));
			for (const [id, frame] of joins(moved, this.#frames(), new Set(d.from.keys()))) moved.find((x) => x.id === id)!.frame = frame;
		}
		if (d.kind === 'move' && d.moved) arrangeStep(this.#host.ws(), t('Move'), d.before);
		if (d.kind === 'resize') arrangeStep(this.#host.ws(), resizeName(d.item), d.before);
		this.#end(e.pointerId);
		return true;
	}

	/** Esc: what's being dragged goes back where it was. */
	cancel(): boolean {
		const d = this.#drag;
		if (!d) return false;
		if (d.kind === 'move') for (const w of this.#items()) {
			const from = d.from.get(w.id);
			if (from) [w.x, w.y] = [from.x, from.y];
		}
		else if (d.kind === 'resize') {
			const { x, y, w, h } = d.from;
			Object.assign(d.item, { x, y, w, h });
			// A text's size and whether its width is fixed are put back as they were, or taken off.
			const item = d.item;
			const was = isWindow(item) ? undefined : d.before.notes.find((n) => n.id === item.id);
			if (was && !isWindow(item)) {
				if (was.size === undefined) delete item.size;
				else item.size = was.size;
				if (was.fixed === undefined) delete item.fixed;
				else item.fixed = was.fixed;
			}
		}
		else this.selected = d.kept;
		this.#end(d.pointer);
		return true;
	}

	#end(pointer: number) {
		this.#drag = null;
		this.guides = [];
		this.box = null;
		this.dock = null;
		this.#pending = null;
		clearTimeout(this.#timer);
		const el = this.#host.el();
		if (el?.hasPointerCapture(pointer)) el.releasePointerCapture(pointer);
	}
}

/** A resize's undo step's name (a window's is one only when it resizes its frame). */
const resizeName = (item: Item): string =>
	isWindow(item) ? t('Resize Window') : isText(item) ? t('Resize Text') : isPicture(item) ? t('Resize Picture') : isFrame(item) ? t('Resize Frame') : t('Resize Note');
