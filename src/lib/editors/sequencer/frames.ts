/* A movie or image strip's thumbnails (docs/editors/sequencer.md#thumbnails), as Blender's
   Video Sequencer draws them: frames side by side along the strip, each the frame of its file at
   its left edge, only those in view. A frame's time is rounded to a step that's the same at
   nearby zooms, so zooming in or out asks again for few. No runes, so it's tested on its own
   (`strips.test.ts`). */

/** The most frames drawn along a strip at once. */
const MOST = 200;

/** The largest of 1, 2 and 5 times a power of ten that's at most `n`, and at least 1. */
export function roundStep(n: number): number {
	if (n < 1) return 1;
	const ten = 10 ** Math.floor(Math.log10(n));
	return [5, 2, 1].map((m) => m * ten).find((s) => s <= n) ?? ten;
}

/** The frames drawn along a strip in view: each one's left in the strip, in pixels, and the
    frame of its file it shows. The strip starts `x` pixels into a lane `lane` wide, `length`
    frames long and `offset` into its file, at `zoom` pixels a frame, each frame drawn `width`
    pixels wide. */
export function frameSlots(x: number, length: number, offset: number, zoom: number, lane: number, width: number): { left: number; frame: number }[] {
	if (width < 1 || zoom <= 0) return [];
	const span = length * zoom;
	const first = Math.max(0, Math.floor(-x / width));
	const last = Math.min(Math.ceil(span / width), Math.ceil((lane - x) / width), first + MOST);
	const step = roundStep(width / zoom);
	const out: { left: number; frame: number }[] = [];
	for (let k = first; k < last; k++) {
		const at = offset + (k * width) / zoom;
		out.push({ left: k * width, frame: Math.max(0, Math.ceil(at / step - 1e-9) * step) });
	}
	return out;
}

/** The size, in pixels on its longer side, to ask a frame for: the least of a few that's as
    large as it's drawn, so strips near in height share them. */
export function frameSize(width: number, height: number): number {
	const need = Math.max(width, height);
	return [64, 128, 256, 512].find((s) => s >= need) ?? 512;
}
