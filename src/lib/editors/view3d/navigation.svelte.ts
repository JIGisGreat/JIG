/* Getting around a 3D Viewer (docs/editors/3d-viewer.md#looking-at-it), as Blender's 3D Viewport
   does: orbit, pan and zoom by the pointer, the numpad's views and steps, Frame All and Frame
   Selected, each view change eased over Blender's Smooth View. The pose is live here while it
   moves, and written to the area once it rests, so the layout isn't saved every frame. */

import type { View3DSpace } from './view3d-space.svelte.ts';
import {
	AXIS_VIEWS, HOME_POSE, ORBIT_STEP, SMOOTH_VIEW, ZOOM_STEP, between, ease, framed, orbited, panned, unitsPerPixel, wrap, zoomed,
	type AxisView, type Pose, type Vec3
} from './view3d-view.ts';

/** How long after the last move the pose is written to the area. */
const SETTLE = 400;

export class Navigation {
	pose = $state<Pose>({ ...HOME_POSE, target: [...HOME_POSE.target] });
	/** The view's size in CSS pixels, set by the canvas. */
	width = $state(1);
	height = $state(1);

	private space: View3DSpace;
	private tween = 0;
	private settling: ReturnType<typeof setTimeout> | undefined;

	constructor(space: View3DSpace) {
		this.space = space;
		if (space.pose) this.pose = $state.snapshot(space.pose) as Pose;
	}

	get aspect(): number {
		return this.width / Math.max(1, this.height);
	}

	/** Whether it's still to be framed: nothing has set where it's looked at from. */
	get unframed(): boolean {
		return !this.space.pose;
	}

	/** Moved now, by the pointer, the tween stopped. */
	set(p: Pose): void {
		cancelAnimationFrame(this.tween);
		this.pose = p;
		this.rest();
	}

	/** Eased to a pose over Smooth View, or set at once. */
	go(to: Pose, smooth = true): void {
		cancelAnimationFrame(this.tween);
		if (!smooth) return this.set(to);
		const from = $state.snapshot(this.pose) as Pose;
		const start = performance.now();
		const step = (now: number) => {
			const t = Math.min(1, (now - start) / SMOOTH_VIEW);
			this.pose = between(from, to, ease(t));
			if (t < 1) this.tween = requestAnimationFrame(step);
			else this.rest();
		};
		this.tween = requestAnimationFrame(step);
	}

	orbit(dx: number, dy: number): void {
		this.set(orbited(this.pose, dx, dy));
	}

	pan(dx: number, dy: number): void {
		this.set(panned(this.pose, dx, dy, unitsPerPixel(this.pose.dist, this.space.lens, this.aspect, this.height)));
	}

	zoom(factor: number, smooth = false): void {
		if (smooth) this.go(zoomed(this.pose, factor));
		else this.set(zoomed(this.pose, factor));
	}

	/** Ctrl+middle-drag: up zooms in, as Blender's. */
	zoomDrag(dy: number): void {
		this.zoom(Math.exp(-dy * 0.01));
	}

	/** Numpad 1, 3 and 7, and with Ctrl their opposites. */
	axis(name: AxisView): void {
		this.go({ ...this.pose, ...AXIS_VIEWS[name] });
	}

	/** Numpad 9: from the other side. */
	opposite(): void {
		const p = this.pose;
		this.go({ ...p, az: wrap(p.az + Math.PI), el: Math.abs(Math.abs(p.el) - Math.PI / 2) < 1e-4 ? -p.el : p.el });
	}

	/** Numpad 4 and 6 orbit left and right, 8 and 2 up and down, by Blender's Orbit step. */
	step(dx: -1 | 0 | 1, dy: -1 | 0 | 1): void {
		const p = this.pose;
		this.go({ ...p, az: wrap(p.az + dx * ORBIT_STEP), el: wrap(p.el + dy * ORBIT_STEP) });
	}

	/** Ctrl+Numpad: pan a tenth of the view. */
	panStep(dx: number, dy: number): void {
		this.pan(dx * this.width * 0.1, dy * this.height * 0.1);
	}

	zoomStep(dir: 1 | -1): void {
		this.zoom(dir > 0 ? ZOOM_STEP : 1 / ZOOM_STEP, true);
	}

	/** Frame a box, keeping the angles: Home's, all of it, and Numpad .'s, what's selected. */
	frame(min: Vec3, max: Vec3, smooth = true): void {
		this.go(framed(this.pose, min, max, this.space.lens, this.aspect, this.space.ortho), smooth);
	}

	/** The pose written to the area once it's still. */
	private rest(): void {
		clearTimeout(this.settling);
		this.settling = setTimeout(() => (this.space.pose = $state.snapshot(this.pose) as Pose), SETTLE);
	}

	/** Write it now: as the area goes. */
	flush(): void {
		cancelAnimationFrame(this.tween);
		if (this.settling === undefined) return;
		clearTimeout(this.settling);
		this.settling = undefined;
		this.space.pose = $state.snapshot(this.pose) as Pose;
	}

	/** Forgotten, as something else is shown: framed again once it's drawn. */
	reset(): void {
		cancelAnimationFrame(this.tween);
		clearTimeout(this.settling);
		this.settling = undefined;
		this.pose = { ...HOME_POSE, target: [...HOME_POSE.target] };
	}
}
