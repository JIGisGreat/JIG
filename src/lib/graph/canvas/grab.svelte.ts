/* G: grab, Blender's move. The selection follows the pointer until a click or Enter keeps it
   where it is, or Esc or a right-click puts it back; X and Y lock it to an axis, Shift+Tab snaps.
   Kept, it drops onto a link and pushes nodes aside as a drag does. One undo step. */

import { setView, viewFor } from '#lib/app/interface.svelte.ts';
import { holdSteps } from '../workflow.svelte.ts';
import type { Canvas, Dragging, Point } from './placing.ts';

export class Grab {
	private state = $state<{ from: Point; start: Map<string, Point>; axis: 'x' | 'y' | null } | null>(null);
	/** Events after a press that ended the move, which the canvas mustn't see either. */
	private swallow = new Set<string>();

	private c: Canvas;
	private dragging: Dragging;
	/** The spacing snapping follows. */
	private grid: () => number;

	constructor(c: Canvas, dragging: Dragging, grid: () => number) {
		this.c = c;
		this.dragging = dragging;
		this.grid = grid;
	}

	get active(): boolean {
		return !!this.state;
	}

	start(): void {
		const { editor } = this.c;
		if (this.state || editor.readonly) return;
		const nodes = editor.nodes.filter((n) => n.selected);
		if (!nodes.length) return;
		holdSteps(true);
		this.state = { from: { ...this.c.pointer() }, start: new Map(nodes.map((n) => [n.id, { ...n.position }])), axis: null };
		this.dragging.start(nodes);
	}

	move(): void {
		if (!this.state) return;
		const { editor, flow, area } = this.c;
		const { start, from, axis } = this.state;
		const pointer = this.c.pointer();
		const zoom = flow.getViewport().zoom;
		const dx = axis === 'y' ? 0 : (pointer.x - from.x) / zoom;
		const dy = axis === 'x' ? 0 : (pointer.y - from.y) / zoom;
		const grid = this.grid();
		const snapping = viewFor(area).snap;
		const snap = (v: number, moved: boolean) => (moved && snapping ? Math.round(v / grid) * grid : v);
		editor.nodes = editor.nodes.map((n) => {
			const p = start.get(n.id);
			return p ? { ...n, position: { x: snap(p.x + dx, axis !== 'y'), y: snap(p.y + dy, axis !== 'x') } } : n;
		});
		this.dragging.move(editor.nodes.filter((n) => start.has(n.id)));
	}

	private end(keep: boolean): void {
		if (!this.state) return;
		const { editor } = this.c;
		const { start } = this.state;
		this.state = null;
		if (keep) {
			this.dragging.stop(editor.nodes.filter((n) => start.has(n.id)));
		} else {
			this.dragging.cancel();
			editor.nodes = editor.nodes.map((n) => (start.has(n.id) ? { ...n, position: start.get(n.id)! } : n));
			// A frame's members follow it back.
			editor.drag(editor.nodes.filter((n) => start.has(n.id)));
			editor.dragStart([]);
		}
		holdSteps(false);
	}

	/** While grabbing, keys are the move's. */
	keys(e: KeyboardEvent): void {
		const key = e.key.toLowerCase();
		if (key === 'escape') this.end(false);
		else if (key === 'enter') this.end(true);
		else if ((key === 'x' || key === 'y') && !e.ctrlKey && !e.metaKey && !e.altKey) {
			this.state!.axis = this.state!.axis === key ? null : key;
			this.move();
		} else if (key === 'tab' && e.shiftKey) {
			setView(this.c.area, 'snap', !viewFor(this.c.area).snap);
			this.move();
		} else if (['shift', 'control', 'alt', 'meta'].includes(key)) return;
		e.preventDefault();
		e.stopPropagation();
	}

	/** A click keeps the move, a right-click puts it back; neither reaches the canvas, nor do
	    the events that follow it (Svelte Flow's pane deselects on a pointer-up). */
	press(e: MouseEvent): void {
		if (e.type === 'pointerdown') this.swallow.clear();
		if (!this.state && !this.swallow.delete(e.type)) return;
		e.preventDefault();
		e.stopPropagation();
		if (!this.state || e.type !== 'pointerdown') return;
		for (const t of ['pointerup', 'mouseup', e.button === 2 ? 'contextmenu' : 'click']) this.swallow.add(t);
		this.end(e.button === 0);
	}
}
