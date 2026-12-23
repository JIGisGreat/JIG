/* The 3D Viewer's pointer and keys (docs/editors/3d-viewer.md#menus-and-keys), Blender's: the
   middle button orbits, with Shift pans and with Ctrl zooms, Alt with the left button standing in
   for it as Emulate 3 Button Mouse does; the wheel zooms, with Ctrl and Shift pans; a click
   selects the part under it; and the numpad's views, the number row as the numpad as Emulate
   Numpad has it, since there are no collections to show. */

import { drawnScale } from '#lib/utils/drawn_scale.ts';
import type { Navigation } from './navigation.svelte.ts';
import type { SceneApi } from './scene-model.ts';
import type { Viewer } from './view3d-menus.ts';

type Mode = 'orbit' | 'pan' | 'zoom' | 'click';

/** A drag or a click over the view. */
export class Pointer {
	/** Whether the press now, or the last, moved: a click that moved isn't one. */
	moved = false;
	private drag: { mode: Mode; x: number; y: number; id: number; scale: number } | null = null;
	private nav: Navigation;
	private api: SceneApi;
	private choose: (part: number | null, extend: boolean) => void;

	constructor(nav: Navigation, api: SceneApi, choose: (part: number | null, extend: boolean) => void) {
		this.nav = nav;
		this.api = api;
		this.choose = choose;
	}

	down(e: PointerEvent): void {
		if (e.button !== 1 && e.button !== 0) return;
		e.preventDefault();
		(e.currentTarget as Element).setPointerCapture(e.pointerId);
		const middle = e.button === 1 || e.altKey;
		const mode: Mode = middle ? (e.shiftKey ? 'pan' : e.ctrlKey ? 'zoom' : 'orbit') : 'click';
		this.drag = { mode, x: e.clientX, y: e.clientY, id: e.pointerId, scale: drawnScale(e.currentTarget as Element) };
		this.moved = false;
	}

	move(e: PointerEvent): void {
		const d = this.drag;
		if (!d || e.pointerId !== d.id) return;
		const dx = (e.clientX - d.x) / d.scale, dy = (e.clientY - d.y) / d.scale;
		if (!this.moved && Math.hypot(dx, dy) < 3) return;
		this.moved = true;
		d.x = e.clientX;
		d.y = e.clientY;
		if (d.mode === 'orbit') this.nav.orbit(dx, dy);
		else if (d.mode === 'pan') this.nav.pan(dx, dy);
		else if (d.mode === 'zoom') this.nav.zoomDrag(dy);
	}

	up(e: PointerEvent): void {
		const d = this.drag;
		if (!d || e.pointerId !== d.id) return;
		this.drag = null;
		const el = e.currentTarget as Element;
		el.releasePointerCapture(e.pointerId);
		if (d.mode !== 'click' || this.moved || !this.api.pick) return;
		const r = el.getBoundingClientRect();
		const shift = e.shiftKey;
		void this.api.pick(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2).then((part) => this.choose(part, shift));
	}

	cancel(): void {
		this.drag = null;
	}

	wheel(e: WheelEvent): void {
		e.preventDefault();
		const step = Math.sign(e.deltaY || e.deltaX);
		if (!step) return;
		if (e.ctrlKey) this.nav.pan(-step * 40, 0);
		else if (e.shiftKey) this.nav.pan(0, -step * 40);
		else this.nav.zoom(step < 0 ? 1.2 : 1 / 1.2);
	}
}

/** A field that takes keys: not a header's choice (a radio) or switch, which keep focus once clicked. */
const typing = (el: EventTarget | null) =>
	el instanceof HTMLElement && (el.isContentEditable || ['TEXTAREA', 'SELECT'].includes(el.tagName) || (el instanceof HTMLInputElement && !['radio', 'checkbox', 'button', 'range'].includes(el.type)));

/** A key over the view, handled: whether it was the viewer's. */
export function viewKey(v: Viewer, e: KeyboardEvent): boolean {
	if (e.defaultPrevented || typing(e.target)) return false;
	const { nav, space } = v;
	const ctrl = e.ctrlKey || e.metaKey;
	const key = e.key.toLowerCase();
	const all = [...Array(v.parts).keys()];
	const digit = /^(?:Numpad|Digit)(\d)$/.exec(e.code)?.[1];
	if (e.altKey && !ctrl && !e.shiftKey && key === 'o') v.open();
	else if (e.altKey && !ctrl && key === 'a') v.select([]);
	else if (ctrl && !e.altKey && key === 'i') {
		const picked = new Set(space.selected);
		v.select(all.filter((i) => !picked.has(i)));
	} else if (e.altKey) return false;
	else if (digit && v.shown.value) numpad(v, Number(digit), ctrl);
	else if (ctrl) return false;
	else if (e.key === 'Home') v.frameAll();
	else if (e.code === 'NumpadDecimal' || (e.key === '.' && !e.shiftKey)) v.frameSelected();
	else if (e.code === 'NumpadAdd' || e.key === '+' || e.key === '=') nav.zoomStep(1);
	else if (e.code === 'NumpadSubtract' || e.key === '-') nav.zoomStep(-1);
	else if (key === 'a' && !e.shiftKey) v.select(all);
	else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
	else return false;
	e.preventDefault();
	return true;
}

function numpad(v: Viewer, n: number, ctrl: boolean): void {
	const nav = v.nav;
	if (n === 1) nav.axis(ctrl ? 'back' : 'front');
	else if (n === 3) nav.axis(ctrl ? 'left' : 'right');
	else if (n === 7) nav.axis(ctrl ? 'bottom' : 'top');
	else if (n === 5) v.toggleOrtho();
	else if (n === 9) nav.opposite();
	else if (n === 4) ctrl ? nav.panStep(1, 0) : nav.step(-1, 0);
	else if (n === 6) ctrl ? nav.panStep(-1, 0) : nav.step(1, 0);
	else if (n === 8) ctrl ? nav.panStep(0, 1) : nav.step(0, 1);
	else if (n === 2) ctrl ? nav.panStep(0, -1) : nav.step(0, -1);
}
