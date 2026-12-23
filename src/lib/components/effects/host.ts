/* What a background effect drawn on a canvas is given
   (docs/editors/window/backgrounds.md#how-theyre-drawn), by the design system's component that
   shows it in the window (`BGRain.svelte` and the others) and by a published page's script
   (`site.ts`, docs/library/sites/publishing.md#background-effects), so the two draw it with the
   same code. No runes and no Svelte: the site's script is built from these modules alone. */

/** What a canvas is drawn at: device pixels to a CSS pixel, and CSS pixels to one of the
    effect's own, the root font size over 16, which Resolution Scale sets (E77). */
export interface Scale {
	dpr: number;
	k: number;
}

export interface Host<S> {
	el: HTMLCanvasElement;
	/** Its settings now, read as it draws. */
	settings: () => S;
	/** Not moving: out of sight, or Reduce Motion. */
	calm: () => boolean;
	/** Reduce Motion: drawn once and still. */
	still: () => boolean;
	/** The scale it starts at. */
	at: Scale;
	/** Falling Code's icons: an icon as an SVG document in the ink, or null while it isn't there. */
	icon?: (name: string, ink: string) => string | null;
}

/** An effect being drawn. */
export interface Running {
	/** A setting changed: drawn again, which matters when still. */
	changed(): void;
	/** Moving again, or still, as it's seen again or Reduce Motion changes. */
	woken(): void;
	/** The screen's density or Resolution Scale now, drawn again at it if it's changed. */
	rescaled(at: Scale): void;
	stop(): void;
}

/** The box's size in the effect's own pixels, and the canvas made that many device pixels, its
    transform set to draw in the effect's pixels. */
export function fit(el: HTMLCanvasElement, ctx: CanvasRenderingContext2D, at: Scale): { w: number; h: number } {
	const { dpr, k } = at;
	el.width = Math.round(el.clientWidth * dpr);
	el.height = Math.round(el.clientHeight * dpr);
	ctx.setTransform(dpr * k, 0, 0, dpr * k, 0, 0);
	return { w: el.clientWidth / k, h: el.clientHeight / k };
}

export const sameScale = (a: Scale, b: Scale): boolean => a.dpr === b.dpr && a.k === b.k;

/** Seconds since the last frame while it moves, at most a twentieth so a frame late doesn't jump. */
export const since = (last: number, now: number, calm: boolean): number => (last && !calm ? Math.min(0.05, (now - last) / 1000) : 0);
