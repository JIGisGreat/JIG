/* Blender's Annotate tool (docs/editors/annotations.md) over a surface: its tool (Select, or
   Annotate, Line, Polygon or Eraser), D held as Blender's key modifier, and a stroke drawn or
   erased a drag at a time. Blender's keys: D and a drag draws, Alt+D a line, Shift+Alt+D a
   polygon a click at a point (Enter, Esc or a right-click ends it), and D and a right-drag
   erases. The surface keeps the strokes and their undo steps (`AnnotateHost`). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { ERASER_PX, keptPoints, PEN_THICKNESS, SAMPLE_PX, erase, type Pen, type Point, type Stroke } from './strokes.ts';

export type AnnotateTool = 'select' | 'draw' | 'line' | 'poly' | 'erase';

export interface AnnotateHost {
	/** The surface's point under a point of the page. */
	at: (e: { clientX: number; clientY: number }) => Point;
	/** Pixels on screen per unit of the surface. */
	scale: () => number;
	pen: () => Pen;
	strokes: () => Stroke[];
	/** Put the strokes as they now are. */
	set: (strokes: Stroke[]) => void;
	/** The strokes as they are, for a step's before. */
	snapshot: () => Stroke[];
	/** The strokes changed from `before`: an undo step named `name`, `deletes` when it left none. */
	step: (name: string, before: Stroke[], deletes?: boolean) => void;
	newId: () => string;
	/** Take the pointer for the drag. */
	capture: (e: PointerEvent) => void;
}

/** What's being drawn, in the surface's units. */
interface Live {
	mode: Exclude<AnnotateTool, 'select'>;
	pointer: number;
	points: Point[];
	/** The pointer, where a line or a polygon's next point would go. */
	next: Point | null;
	before?: Stroke[];
}

export class Annotating {
	tool = $state<AnnotateTool>('select');
	/** D is held, Blender's key modifier for annotating. */
	held = $state(false);
	/** The stroke being drawn, as an SVG polyline's points, and the pen it's drawn with. */
	shown = $state<{ points: Point[]; colour?: string; thickness: number } | null>(null);
	/** The eraser's place and reach on the page while it's in use. */
	eraser = $state<{ x: number; y: number; r: number } | null>(null);

	#host: AnnotateHost;
	#live: Live | null = null;
	/** A right-click that erased or ended a polygon isn't a menu. */
	#noMenu = false;

	constructor(host: AnnotateHost) {
		this.#host = host;
	}

	/** Whether a press would draw rather than select: an annotate tool, or D held. */
	get drawing(): boolean {
		return this.held || this.tool !== 'select' || !!this.#live;
	}

	/** A polygon is being drawn, which Enter or Esc ends: Esc is its, not the window's. */
	get polygon(): boolean {
		return this.#live?.mode === 'poly';
	}

	/** A key went down, `over` the surface or not; true if it was the tool's. */
	keydown(e: KeyboardEvent, over = true): boolean {
		const live = this.#live;
		if (live?.mode === 'poly' && (e.key === 'Enter' || e.key === 'Escape')) {
			e.preventDefault();
			this.#finish();
			return true;
		}
		if (!over || e.code !== 'KeyD' || e.ctrlKey || e.metaKey) return false;
		e.preventDefault();
		this.held = true;
		return true;
	}

	keyup(e: KeyboardEvent): void {
		if (e.code === 'KeyD') this.held = false;
	}

	/** The window lost the keyboard: D is no longer held. */
	blur(): void {
		this.held = false;
	}

	/** A press on the surface; true if it draws, erases or adds a polygon's point. */
	down(e: PointerEvent): boolean {
		const live = this.#live;
		if (live?.mode === 'poly') {
			e.preventDefault();
			e.stopPropagation();
			if (e.button === 2) {
				this.#noMenu = true;
				this.#finish();
			} else if (e.button === 0) live.points.push(this.#host.at(e));
			this.#show();
			return true;
		}
		const mode = this.#modeOf(e);
		if (!mode) return false;
		e.preventDefault();
		e.stopPropagation();
		this.#host.capture(e);
		const p = this.#host.at(e);
		this.#live = { mode, pointer: e.pointerId, points: [p], next: null };
		if (mode === 'erase') {
			this.#noMenu = e.button === 2;
			this.#live.before = this.#host.snapshot();
			this.#erase(p, p, e);
		}
		this.#show();
		return true;
	}

	#modeOf(e: PointerEvent): Live['mode'] | null {
		if (this.held) {
			if (e.button === 2) return 'erase';
			if (e.button !== 0) return null;
			return e.altKey && e.shiftKey ? 'poly' : e.altKey ? 'line' : 'draw';
		}
		return e.button === 0 && this.tool !== 'select' ? this.tool : null;
	}

	/** The pointer moved; true if a stroke of this took it. */
	move(e: PointerEvent): boolean {
		const live = this.#live;
		if (!live) {
			if (this.eraser) this.eraser = null;
			return false;
		}
		if (live.mode === 'poly') {
			live.next = this.#host.at(e);
			this.#show();
			return true;
		}
		if (e.pointerId !== live.pointer) return false;
		const k = this.#host.scale();
		const events = live.mode === 'draw' ? (e.getCoalescedEvents?.() ?? []) : [];
		for (const c of events.length ? events : [e]) {
			const p = this.#host.at(c);
			const last = live.points.at(-1)!;
			if (live.mode === 'erase') this.#erase(last, p, c);
			else if (live.mode === 'line') live.next = p;
			else if (Math.hypot(p.x - last.x, p.y - last.y) * k >= SAMPLE_PX) live.points.push(p);
			if (live.mode === 'erase') live.points = [p];
		}
		this.#show();
		return true;
	}

	/** The pointer was let go; true if it ended a drag of this. */
	up(e: PointerEvent): boolean {
		const live = this.#live;
		if (!live || live.mode === 'poly' || e.pointerId !== live.pointer) return !!live;
		this.#finish();
		return true;
	}

	/** A right-click that was the tool's isn't a menu. */
	contextmenu(e: MouseEvent): boolean {
		if (!this.#noMenu && !this.held) return false;
		this.#noMenu = false;
		e.preventDefault();
		e.stopPropagation();
		return true;
	}

	/** Leave a stroke being drawn, keeping what's drawn. */
	stop(): void {
		if (this.#live) this.#finish();
	}

	#erase(from: Point, to: Point, e: { clientX: number; clientY: number }): void {
		const k = this.#host.scale();
		const r = ERASER_PX / k;
		// Along the way from the last place, so a quick drag misses nothing between.
		const n = Math.max(1, Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / (r / 2)));
		let strokes = this.#host.strokes();
		const was = strokes;
		for (let i = 1; i <= n; i++) strokes = erase(strokes, { x: from.x + ((to.x - from.x) * i) / n, y: from.y + ((to.y - from.y) * i) / n }, r, this.#host.newId);
		if (strokes !== was) this.#host.set(strokes);
		this.eraser = { x: e.clientX, y: e.clientY, r: ERASER_PX };
	}

	#show(): void {
		const live = this.#live;
		if (!live || live.mode === 'erase') {
			this.shown = null;
			return;
		}
		const pen = this.#host.pen();
		this.shown = { points: live.next ? [...live.points, live.next] : [...live.points], colour: pen.colour, thickness: pen.thickness ?? PEN_THICKNESS };
	}

	#finish(): void {
		const live = this.#live;
		this.#live = null;
		this.shown = null;
		this.eraser = null;
		if (!live) return;
		if (live.mode === 'erase') {
			// Named as the Node Editor's history names it (`graph/workflow/steps.ts`): none left is
			// Delete Annotations.
			const deletes = !this.#host.strokes().length;
			this.#host.step(deletes ? t('Delete Annotations') : t('Erase Annotation'), live.before ?? [], deletes);
			return;
		}
		const pts = live.mode === 'line' && live.next ? [live.points[0], live.next] : live.points;
		const before = this.#host.snapshot();
		const pen = this.#host.pen();
		const stroke: Stroke = { id: this.#host.newId(), points: keptPoints(pts, this.#host.scale(), live.mode === 'draw') };
		if (pen.colour) stroke.colour = pen.colour;
		if (pen.thickness && pen.thickness !== PEN_THICKNESS) stroke.thickness = pen.thickness;
		this.#host.set([...this.#host.strokes(), stroke]);
		this.#host.step(t('Annotate'), before);
	}
}
