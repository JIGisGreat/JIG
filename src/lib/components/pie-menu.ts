// What `PieMenu.svelte` does that isn't drawing: where each slice goes, as Blender lays a pie
// out, which slice the pointer's direction picks, and each wedge's outline.

/** The most slices a pie has, as Blender's. */
export const PIE_SLOTS = 8;

/** Each slot's direction in degrees, clockwise from the right on screen (y grows down), in
    Blender's order: left, right, bottom, top, then top-left, top-right, bottom-left and
    bottom-right. A pie of three items is left, right and bottom. */
export const PIE_ANGLES = [180, 0, 90, 270, 225, 315, 135, 45] as const;

/** Each slot's number, the number pad's key in its direction, as Blender picks a pie's slices
    with them: 4 left, 6 right, 2 bottom, 8 top, then 7, 9, 1 and 3 the corners. */
export const PIE_NUMBERS = [4, 6, 2, 8, 7, 9, 1, 3] as const;

/** The slots going clockwise from the top, as a list of them reads round the pie: top, top-right,
    right, bottom-right, bottom, bottom-left, left, top-left. */
export const PIE_CLOCKWISE = [3, 5, 1, 7, 2, 6, 0, 4] as const;

/** The slot a key picks by its number, the main row's 1 to 9 as the number pad's, so 8 is the
    top whichever is pressed; -1 for none (5 is the centre), or a slot past `count`. */
export function sliceForKey(code: string, count: number): number {
	const digit = /^(?:Digit|Numpad)([1-9])$/.exec(code);
	const slot = digit ? PIE_NUMBERS.indexOf(Number(digit[1]) as (typeof PIE_NUMBERS)[number]) : -1;
	return slot < count ? slot : -1;
}

/** The angle between two directions in degrees, 0 to 180. */
function apart(a: number, b: number): number {
	const d = Math.abs(a - b) % 360;
	return d > 180 ? 360 - d : d;
}

/** The slot the pointer points to, `dx`, `dy` from the centre: the nearest in direction of the
    first `count` that `has` an item, or -1 while it's within `threshold` of the centre, as
    Blender's pie threshold. */
export function sliceAt(dx: number, dy: number, count: number, threshold: number, has: (i: number) => boolean = () => true): number {
	if (count <= 0 || Math.hypot(dx, dy) < threshold) return -1;
	const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
	let best = -1;
	let gap = Infinity;
	for (let i = 0; i < Math.min(count, PIE_SLOTS); i++) {
		if (!has(i)) continue;
		const d = apart(angle, PIE_ANGLES[i]);
		if (d < gap) [best, gap] = [i, d];
	}
	return best;
}

/** A point `r` from the centre in slot `i`'s direction. */
export function slotPoint(i: number, r: number): { x: number; y: number } {
	const a = (PIE_ANGLES[i] * Math.PI) / 180;
	return { x: Math.cos(a) * r, y: Math.sin(a) * r };
}

/** Slot `i`'s wedge as an SVG path about (0, 0), a ring's eighth from `inner` to `outer`, each
    edge drawn `inset` inside its share so a stroke as wide as twice that rounds its corners
    and leaves a gap between wedges. */
export function wedgePath(i: number, inner: number, outer: number, inset: number): string {
	const mid = (PIE_ANGLES[i] * Math.PI) / 180;
	const half = Math.PI / PIE_SLOTS;
	const ri = inner + inset;
	const ro = outer - inset;
	// The edges are lines `inset` from each side's ray, so the gap is even all along.
	const at = (r: number, side: -1 | 1) => {
		const a = mid + side * (half - Math.asin(Math.min(1, inset / r)));
		return `${(Math.cos(a) * r).toFixed(2)} ${(Math.sin(a) * r).toFixed(2)}`;
	};
	return `M ${at(ri, -1)} L ${at(ro, -1)} A ${ro} ${ro} 0 0 1 ${at(ro, 1)} L ${at(ri, 1)} A ${ri} ${ri} 0 0 0 ${at(ri, -1)} Z`;
}

/** Whether (x, y) is inside slot `i`'s wedge as `wedgePath` draws it, less its rounding. */
function inWedge(i: number, x: number, y: number, ri: number, ro: number, inset: number): boolean {
	const r = Math.hypot(x, y);
	if (r < ri || r > ro) return false;
	const angle = (Math.atan2(y, x) * 180) / Math.PI;
	const half = 180 / PIE_SLOTS - (Math.asin(Math.min(1, inset / r)) * 180) / Math.PI;
	return apart(angle, PIE_ANGLES[i]) <= half;
}

/** How wide a row of text can be in slot `i`'s wedge, centred on `x` across the rows from `top`
    to `bottom` (y about the centre), so a name too long for it is cut short inside the wedge:
    the top's narrows toward the centre. */
export function rowWidth(i: number, x: number, top: number, bottom: number, inner: number, outer: number, inset: number): number {
	const [ri, ro, m] = [inner + inset * 1.5, outer - inset * 1.5, inset * 1.5];
	let half = outer;
	for (let y = top; y <= bottom; y += Math.max(1, (bottom - top) / 4)) {
		let w = 0;
		while (w < half && inWedge(i, x - w, y, ri, ro, m) && inWedge(i, x + w, y, ri, ro, m)) w++;
		half = Math.min(half, w);
	}
	return half * 2;
}

/** A name for the centre: whole, without the "…" or "..." that says a command asks for more. */
export function centreName(label: string): string {
    return label.replace(/\s*(…|\.{3})\s*$/, '');
}
