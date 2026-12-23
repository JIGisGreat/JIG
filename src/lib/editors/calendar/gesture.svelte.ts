/* Pressing and dragging in a Calendar editor's days (docs/editors/calendar.md#making-and-changing):
   across empty time or days to make an event there, an event or a task to move it, an event's
   bottom edge to change its end. A click selects (with Ctrl and Shift as every list's) and opens
   the card. The day under the pointer is the element marked `data-day`, and among the hours
   (`data-timed`) the minute is from its top; what's drawn over them is looked through. */

import { daysBetween, minutesBetween, shifted, wall } from './calendar.svelte.ts';
import { movable, type CalendarView } from './calendar-view.svelte.ts';

export interface Point {
	day: string;
	/** Minutes from midnight, among the hours; null in a row of days. */
	minute: number | null;
}

/** Minutes a drag among the hours snaps to. */
export const SNAP = 15;
const snap = (m: number) => Math.round(m / SNAP) * SNAP;
/** How far the pointer moves before a press is a drag, in pixels. */
const DRAG = 4;

/** The day (and minute) under the pointer, looking through what's drawn over the days. */
export function pointAt(root: HTMLElement, x: number, y: number): Point | null {
	root.classList.add('cg-pointing');
	const el = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-day]');
	root.classList.remove('cg-pointing');
	if (!el || !root.contains(el)) return null;
	const day = el.dataset.day!;
	if (el.dataset.timed === undefined) return { day, minute: null };
	const r = el.getBoundingClientRect();
	return { day, minute: Math.max(0, Math.min(1440, ((y - r.top) / r.height) * 1440)) };
}

export class Gesture {
	readonly #cv: CalendarView;
	readonly #root: () => HTMLElement | undefined;

	constructor(cv: CalendarView, root: () => HTMLElement | undefined) {
		this.#cv = cv;
		this.#root = root;
	}

	/** The press under way: what it does, to what (an item's key), and from and to where. */
	active = $state<{ kind: 'create' | 'move' | 'resize' | 'select'; key: string | null; from: Point; to: Point; moved: boolean; x: number; y: number } | null>(null);

	/** Whole days and minutes it has moved, snapped. */
	days = $derived(this.active ? daysBetween(wall(this.active.from.day), wall(this.active.to.day)) : 0);
	minutes = $derived.by(() => {
		const a = this.active;
		if (!a || a.from.minute === null || a.to.minute === null) return 0;
		return snap(a.to.minute - a.from.minute);
	});
	/** The keys being moved: the one pressed, with what's selected if it's among them. */
	moving = $derived.by(() => {
		const a = this.active;
		if (!a?.moved || !a.key || (a.kind !== 'move' && a.kind !== 'resize')) return new Set<string>();
		return new Set(this.#cv.pk.marked.has(a.key) ? this.#cv.pk.chosen : [a.key]);
	});

	down(e: PointerEvent): void {
		const root = this.#root();
		const target = e.target as HTMLElement;
		if (!root || e.button !== 0 || target.closest('button, input, .ac-check, [data-no-press]')) return;
		const from = pointAt(root, e.clientX, e.clientY);
		const key = target.closest<HTMLElement>('[data-key]')?.dataset.key ?? null;
		if (!from && !key) return;
		const item = key ? this.#cv.by_key.get(key) : undefined;
		const kind = !key ? 'create' : item && movable(item) ? (target.closest('.cg-resize') ? 'resize' : 'move') : 'select';
		const at = from ?? { day: '', minute: null };
		this.active = { kind, key, from: at, to: at, moved: false, x: e.clientX, y: e.clientY };
		root.setPointerCapture(e.pointerId);
		e.preventDefault();
	}

	move(e: PointerEvent): void {
		const a = this.active;
		const root = this.#root();
		if (!a || !root) return;
		if (!a.moved && Math.hypot(e.clientX - a.x, e.clientY - a.y) < DRAG) return;
		const to = pointAt(root, e.clientX, e.clientY);
		this.active = { ...a, moved: a.kind !== 'select' && !!a.from.day, to: to ?? a.to };
	}

	up(e: PointerEvent): void {
		const a = this.active;
		const cv = this.#cv;
		const { days, minutes } = this;
		this.active = null;
		if (!a) return;
		if (a.kind === 'create') {
			if (!a.moved) {
				cv.card = null;
				cv.pk.selectAll(false);
				return;
			}
			cv.draft(this.#made(a.from, a.to), e.clientX, e.clientY);
			return;
		}
		if (!a.key) return;
		if (a.moved) {
			void cv.moveBy(a.key, a.kind === 'resize' ? minutes : days * 1440 + minutes, a.kind === 'resize');
			return;
		}
		cv.click(e, a.key);
		if (!e.ctrlKey && !e.metaKey && !e.shiftKey) cv.card = { key: a.key, draft: null, x: e.clientX, y: e.clientY };
	}

	cancel(): void {
		this.active = null;
	}

	/** The new event a drag from `a` to `b` makes: among the hours, the times between them
	    (snapped, a quarter of an hour at least); across days, all day on each. */
	#made(a: Point, b: Point): { start: string; end: string; all_day: boolean } {
		if (a.minute === null || b.minute === null) {
			const [first, last] = a.day <= b.day ? [a.day, b.day] : [b.day, a.day];
			return { start: first, end: last, all_day: true };
		}
		const at = (p: Point, m: number) => shifted(`${p.day}T00:00`, m);
		let start = at(a, snap(a.minute));
		let end = at(b, snap(b.minute));
		if (minutesBetween(start, end) < 0) [start, end] = [end, start];
		if (minutesBetween(start, end) < SNAP) end = shifted(start, SNAP);
		return { start, end, all_day: false };
	}
}
