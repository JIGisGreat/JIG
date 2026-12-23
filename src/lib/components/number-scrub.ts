/* NumberField's drag, press and arrows (docs/editors/window/forms.md#number-fields), and Backspace
   over a field putting back its default: what the pointer does to a number, apart from how the
   field draws it. */

/** What a scrub reads of its field as it goes, and what it asks of it. */
export interface Scrubbed {
	readonly value: number;
	readonly min?: number;
	readonly max?: number;
	readonly integer: boolean;
	readonly step?: number;
	/** Value change per pixel dragged. */
	readonly per_px: number;
	readonly blocked: boolean;
	change(v: number): void;
	stepBy(dir: -1 | 1): void;
	edit(): void;
}

const DRAG_THRESHOLD = 3;

function lock(el: HTMLElement): void {
	try {
		// A promise in Chromium, which rejects when it's refused; nothing in Firefox.
		void Promise.resolve(el.requestPointerLock()).catch(() => {});
	} catch {
		/* not allowed here: scrub without it */
	}
}

/** A drag goes on past the screen's edge, as Blender's does: once it starts, the pointer is
    locked (hidden, and back where it was on release) and moves are added up (b9f3). Without the
    lock (touch, or a browser that refuses) it scrubs by how far the pointer has moved. A press
    without a drag steps by the arrow pressed, or starts typing. */
export class Scrub {
	private last_x = 0;
	private moved = 0;
	private was_locked = false;
	private scrubbed = 0;
	private dragging = false;
	// The arrow pressed, which a click on steps by; a drag from it scrubs, as Blender's does.
	private arrow_dir: -1 | 0 | 1 = 0;

	constructor(private readonly f: Scrubbed) {}

	down = (e: PointerEvent): void => {
		if (this.f.blocked || e.button !== 0) return;
		const pressed = (e.target as HTMLElement).closest<HTMLElement>('.nf-arrow');
		this.arrow_dir = pressed ? (pressed.classList.contains('is-end') ? 1 : -1) : 0;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		this.last_x = e.clientX;
		this.moved = 0;
		this.was_locked = false;
		this.scrubbed = this.f.value;
		this.dragging = false;
	};

	move = (e: PointerEvent): void => {
		const { f } = this;
		const el = e.currentTarget as HTMLElement;
		const locked = document.pointerLockElement === el;
		if (!locked && !el.hasPointerCapture(e.pointerId)) return;
		// Chromium's first move under a new lock can jump, so it's skipped.
		const dx = !locked ? e.clientX - this.last_x : this.was_locked ? e.movementX : 0;
		this.was_locked = locked;
		this.last_x = e.clientX;
		if (!this.dragging) {
			this.moved += dx;
			if (Math.abs(this.moved) < DRAG_THRESHOLD) return;
			this.dragging = true;
			if (e.pointerType === 'mouse') lock(el);
			this.scrubbed += this.moved * f.per_px;
		} else {
			this.scrubbed += dx * f.per_px * (e.shiftKey ? 0.1 : 1);
		}
		// Kept within bounds, so dragging back from past the end moves it at once.
		if (f.min !== undefined) this.scrubbed = Math.max(this.scrubbed, f.min);
		if (f.max !== undefined) this.scrubbed = Math.min(this.scrubbed, f.max);
		let v = this.scrubbed;
		if (e.ctrlKey) {
			const snap = f.integer ? 1 : (f.step ?? 0.1);
			v = Math.round(v / snap) * snap;
		}
		f.change(v);
	};

	up = (e: PointerEvent): void => {
		const el = e.currentTarget as HTMLElement;
		const locked = document.pointerLockElement === el;
		if (locked) document.exitPointerLock();
		if (!el.hasPointerCapture(e.pointerId) && !locked) return;
		if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
		if (!this.dragging) {
			if (this.arrow_dir) this.f.stepBy(this.arrow_dir);
			else this.f.edit();
		}
		this.dragging = false;
	};
}

// ── Backspace puts back the default ─────────────────────────────────────────────────

// The field under the pointer that has a default, and what puts it back: one listener for every
// field, added the first time one is pointed at, rather than one per field.
let hovered: (() => void) | null = null;
let listening = false;

const typing = (t: EventTarget | null) =>
	t instanceof HTMLInputElement || t instanceof HTMLTextAreaElement || (t instanceof HTMLElement && t.isContentEditable);

/** The pointer is over a field with a default: Backspace puts it back with `reset`. */
export function pointedAt(reset: () => void): void {
	if (!listening) {
		listening = true;
		window.addEventListener('keydown', (e) => {
			if (e.key !== 'Backspace' || !hovered || e.defaultPrevented || typing(e.target)) return;
			e.preventDefault();
			hovered();
		});
	}
	hovered = reset;
}

/** The pointer has left the field whose `reset` it was over (or the field has gone). */
export function leftOff(reset: () => void): void {
	if (hovered === reset) hovered = null;
}
