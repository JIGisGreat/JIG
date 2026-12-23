/* How the Sequencer's Preview is looked at (docs/editors/sequencer.md#the-preview), as the Video
   Player's frame is, with the Image Viewer's maths (`../image/image-view.ts`): a zoom and the
   frame's point at the Preview's centre, kept with the area; none fits the frame to the Preview,
   as Blender's Frame All there does. The wheel zooms by 1.25 about the pointer, a middle-drag
   pans, Numpad 1, 2, 4 and 8 zoom 1:1 to 1:8, and the keys go to the Preview while the pointer
   is over it. One per area's component. */

import { clampZoom, fitted, panned, placed, zoomed, type Size, type View } from '../image/image-view.ts';
import type { SequencerSpace } from './sequencer-space.svelte.ts';

export class PreviewView {
	/** The Preview's size in pixels, which its component measures. */
	box = $state<Size>({ width: 0, height: 0 });
	/** Whether the pointer is over it, so the view's keys go to it. */
	hovered = $state(false);

	constructor(private space: SequencerSpace, private image: () => Size) {}

	/** The frame's size, the sequence's. */
	private frame(): Size {
		return this.image();
	}

	/** The view as drawn: fitted while the area has none of its own. */
	shown = $derived.by((): View | null => {
		const image = this.frame();
		if (!this.box.width || !this.box.height || !image.width || !image.height) return null;
		return this.space.look ?? fitted(image, this.box);
	});

	/** Where the frame is drawn in the Preview, and how big. */
	rect = $derived(this.shown ? placed(this.shown, this.frame(), this.box) : null);

	private set(v: View): void {
		this.space.look = { zoom: v.zoom, x: v.x, y: v.y };
	}

	/** Home: the frame fitted to the Preview again. */
	home(): void {
		this.space.look = null;
	}

	/** A zoom, about a point in the Preview or its centre. */
	zoomTo(zoom: number, at?: { x: number; y: number }): void {
		if (this.shown) this.set(zoomed(this.shown, clampZoom(zoom), this.box, at));
	}

	zoomBy(step: number, at?: { x: number; y: number }): void {
		if (this.shown) this.zoomTo(this.shown.zoom * step, at);
	}

	/** A drag of `dx`, `dy` on screen. */
	pan(dx: number, dy: number): void {
		if (this.shown) this.set(panned(this.shown, dx, dy));
	}
}
