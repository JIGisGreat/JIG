/* The 3D Viewer's view (docs/editors/3d-viewer.md#looking-at-it), as Blender's 3D Viewport keeps
   one: a point looked at, how far away, and a turntable's two angles about it, Z up, with Blender's
   viewport lens (its focal length on a 72 mm sensor fitted to the wider side) and its numpad views.
   No three.js here, so it's tested beside it (`view3d-view.test.ts`). */

export type Vec3 = [number, number, number];

/** Where the view is: the point it turns about, its distance from it, and the turntable's
    angles in radians: `az` about Z from the front (0 looks along +Y), `el` above the floor. */
export interface Pose {
	target: Vec3;
	dist: number;
	az: number;
	el: number;
}

export const HOME_POSE: Readonly<Pose> = { target: [0, 0, 0], dist: 12, az: Math.PI / 4.8, el: Math.PI / 6.5 };

/** Blender's viewport lens and clipping. */
export const LENS = { default: 50, min: 1, max: 5000 };
export const CLIP = { start: 0.01, end: 1000 };
const SENSOR = 72;

/** Blender's Orbit step, Numpad 2, 4, 6 and 8, and its zoom step, the wheel's. */
export const ORBIT_STEP = Math.PI / 12;
export const ZOOM_STEP = 1.2;

const DEG = Math.PI / 180;

/** The numpad's views, as angles: Numpad 1, 3 and 7, and with Ctrl their opposites. */
export const AXIS_VIEWS = {
	front: { az: 0, el: 0 },
	back: { az: Math.PI, el: 0 },
	right: { az: 90 * DEG, el: 0 },
	left: { az: -90 * DEG, el: 0 },
	top: { az: 0, el: 90 * DEG },
	bottom: { az: 0, el: -90 * DEG }
} as const;

export type AxisView = keyof typeof AXIS_VIEWS;

/** An angle as one from -π to π. */
export const wrap = (a: number): number => {
	const t = (a + Math.PI) % (2 * Math.PI);
	return (t < 0 ? t + 2 * Math.PI : t) - Math.PI;
};

const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

/** The view's own axes in the world: right, up, and back (from the target towards the eye). */
export function basis(az: number, el: number): { right: Vec3; up: Vec3; back: Vec3 } {
	const ca = Math.cos(az), sa = Math.sin(az), ce = Math.cos(el), se = Math.sin(el);
	const back: Vec3 = [sa * ce, -ca * ce, se];
	const right: Vec3 = [ca, sa, 0];
	return { right, up: cross(back, right), back };
}

/** Where the eye is. */
export function eye(p: Pose): Vec3 {
	const { back } = basis(p.az, p.el);
	return [p.target[0] + back[0] * p.dist, p.target[1] + back[1] * p.dist, p.target[2] + back[2] * p.dist];
}

/** The camera's rotation as a quaternion (x, y, z, w): about Z by `az`, after tilting a camera
    that looks down (along -Z) up to the horizon less `el`. */
export function quaternion(az: number, el: number): [number, number, number, number] {
	const h = (Math.PI / 2 - el) / 2, z = az / 2;
	const [sx, cx, sz, cz] = [Math.sin(h), Math.cos(h), Math.sin(z), Math.cos(z)];
	return [cz * sx, sz * sx, sz * cx, cz * cx];
}

/** The vertical field of view, in radians, of a lens in millimetres on Blender's viewport sensor,
    fitted to the wider side as its Sensor Fit Auto is. */
export function verticalFov(lens: number, aspect: number): number {
	const half = SENSOR / 2 / Math.max(LENS.min, lens);
	return 2 * Math.atan(aspect >= 1 ? half / aspect : half);
}

/** Half the height an orthographic view shows at a distance, matching the perspective one there. */
export const orthoHalfHeight = (dist: number, lens: number, aspect: number): number => dist * Math.tan(verticalFov(lens, aspect) / 2);

/** The narrower of the view's two fields of view. */
function narrowFov(lens: number, aspect: number): number {
	const vertical = verticalFov(lens, aspect);
	return Math.min(vertical, 2 * Math.atan(Math.tan(vertical / 2) * aspect));
}

/** How far away a sphere fits the view, its narrower side included: an orthographic view fits
    the sphere's width, a perspective one its silhouette from a point. */
export function fitDistance(radius: number, lens: number, aspect: number, ortho = false): number {
	const half = narrowFov(lens, aspect) / 2;
	return Math.max(radius, 1e-4) / (ortho ? Math.tan(half) : Math.sin(half));
}

/** World units a pixel is at the target, for panning: the view's height there over its pixels'. */
export const unitsPerPixel = (dist: number, lens: number, aspect: number, height: number): number =>
	(2 * orthoHalfHeight(dist, lens, aspect)) / Math.max(1, height);

/** The pose that frames a box, keeping its angles: centred on it at the distance it fits. */
export function framed(p: Pose, min: Vec3, max: Vec3, lens: number, aspect: number, ortho: boolean): Pose {
	const target: Vec3 = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
	const radius = Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2;
	return { ...p, target, dist: Math.max(fitDistance(radius, lens, aspect, ortho), 1e-3) };
}

/** Moved by a drag in pixels: orbited as Blender's turntable turns, dragged right turning the
    scene right and dragged down showing it from above. */
export const orbited = (p: Pose, dx: number, dy: number, speed = 0.3 * DEG): Pose => ({ ...p, az: wrap(p.az - dx * speed), el: wrap(p.el + dy * speed) });

/** Panned by a drag in pixels, the scene following the pointer. */
export function panned(p: Pose, dx: number, dy: number, perPixel: number): Pose {
	const { right, up } = basis(p.az, p.el);
	const t = p.target.map((v, i) => v - right[i] * dx * perPixel + up[i] * dy * perPixel) as Vec3;
	return { ...p, target: t };
}

/** Zoomed in (`factor` above 1) or out, the target kept. */
export const zoomed = (p: Pose, factor: number): Pose => ({ ...p, dist: Math.min(1e6, Math.max(1e-4, p.dist / factor)) });

/** A step of the way from one pose to another, `t` from 0 to 1, turning the short way round. */
export function between(a: Pose, b: Pose, t: number): Pose {
	const mix = (x: number, y: number) => x + (y - x) * t;
	return {
		target: a.target.map((v, i) => mix(v, b.target[i])) as Vec3,
		dist: Math.exp(mix(Math.log(a.dist), Math.log(b.dist))),
		az: wrap(a.az + wrap(b.az - a.az) * t),
		el: wrap(a.el + wrap(b.el - a.el) * t)
	};
}

/** Blender's Smooth View: how long a view change takes, in milliseconds, and its easing. */
export const SMOOTH_VIEW = 200;
export const ease = (t: number): number => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

/** Which numpad view the angles are, or null for a view of the user's own. */
export function axisView(az: number, el: number): AxisView | null {
	const near = (a: number, b: number) => Math.abs(wrap(a - b)) < 1e-4;
	if (near(el, AXIS_VIEWS.top.el)) return 'top';
	if (near(el, AXIS_VIEWS.bottom.el)) return 'bottom';
	if (!near(el, 0)) return null;
	for (const name of ['front', 'back', 'right', 'left'] as const) if (near(az, AXIS_VIEWS[name].az)) return name;
	return null;
}

/** A world direction as the view draws it, for the navigation gizmo: across, up the screen, and
    towards the viewer. */
export function onScreen(v: Vec3, az: number, el: number): Vec3 {
	const { right, up, back } = basis(az, el);
	const dot = (a: Vec3) => a[0] * v[0] + a[1] * v[1] + a[2] * v[2];
	return [dot(right), dot(up), dot(back)];
}

/** The angles that look along an axis from its positive end, as clicking the gizmo's does. */
export function fromAxis(axis: 'x' | 'y' | 'z', positive: boolean): { az: number; el: number } {
	if (axis === 'z') return positive ? AXIS_VIEWS.top : AXIS_VIEWS.bottom;
	if (axis === 'x') return positive ? AXIS_VIEWS.right : AXIS_VIEWS.left;
	return positive ? AXIS_VIEWS.back : AXIS_VIEWS.front;
}
