/* Strokes across links: Ctrl+right-drag cuts them (Blender's knife), Shift+right-drag puts a
   reroute on each. */

import { registry } from '../registry.svelte.ts';
import type { Canvas, Point } from './placing.ts';

export class Stroke {
	/** The line drawn so far, in screen coordinates, while a stroke is under way. */
	line = $state<Point[] | null>(null);
	mode = $state<'cut' | 'reroute'>('cut');

	private c: Canvas;

	constructor(c: Canvas) {
		this.c = c;
	}

	start(e: PointerEvent): void {
		const ctrl = e.ctrlKey || e.metaKey;
		if (e.button !== 2 || ctrl === e.shiftKey || registry.status !== 'ready' || this.c.editor.readonly) return;
		this.mode = ctrl ? 'cut' : 'reroute';
		this.line = [{ x: e.clientX, y: e.clientY }];
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		e.preventDefault();
		e.stopPropagation();
	}

	move(e: PointerEvent): void {
		if (this.line) this.line = [...this.line, { x: e.clientX, y: e.clientY }];
	}

	end(e: PointerEvent): void {
		if (!this.line) return;
		const line = this.line;
		this.line = null;
		(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
		if (line.length < 2) return;
		const { editor, flow } = this.c;
		const hits = linksCrossed(e.currentTarget as HTMLElement, line, (p) => flow.flowToScreenPosition(p));
		if (this.mode === 'cut') editor.removeEdges(hits.map((h) => h.edge));
		else editor.addReroutes(hits.map((h) => ({ edge: h.edge, at: flow.screenToFlowPosition(h.at) })));
	}
}

/** Links whose drawn curve crosses the polyline, and where (screen coordinates): the node
    editor's, and the Dashboard's Wiring view's (docs/editors/dashboard/wiring.md#the-wiring-view).
    */
export function linksCrossed(root: HTMLElement, line: Point[], toScreen: (p: Point) => Point): { edge: string; at: Point }[] {
	const hit: { edge: string; at: Point }[] = [];
	for (const el of root.querySelectorAll<SVGGElement>('.svelte-flow__edge[data-id]')) {
		const path = el.querySelector<SVGPathElement>('path.svelte-flow__edge-path');
		if (!path) continue;
		const length = path.getTotalLength();
		const steps = Math.min(200, Math.max(8, Math.ceil(length / 10)));
		let prev: Point | null = null;
		let at: Point | null = null;
		for (let i = 0; i <= steps && !at; i++) {
			const p = path.getPointAtLength((length * i) / steps);
			const pt = toScreen({ x: p.x, y: p.y });
			if (prev && line.some((a, j) => j > 0 && segmentsCross(line[j - 1], a, prev!, pt))) {
				at = { x: (prev.x + pt.x) / 2, y: (prev.y + pt.y) / 2 };
			}
			prev = pt;
		}
		if (at) hit.push({ edge: el.dataset.id!, at });
	}
	return hit;
}

function segmentsCross(a: Point, b: Point, c: Point, d: Point): boolean {
	const side = (p: Point, q: Point, r: Point) => Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
	return side(a, b, c) !== side(a, b, d) && side(c, d, a) !== side(c, d, b);
}
