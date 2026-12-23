/* What a background effect's canvas is drawn at (E77): the screen's pixels to a CSS pixel,
   followed as the window moves to a screen of another density, and the root font size's share of
   the browser's 16px, which Resolution Scale sets (docs/editors/preferences/interface.md), so its
   sizes grow as every rem does. An effect lays itself out in units of that share and draws with
   the two together. */

import { createSubscriber } from 'svelte/reactivity';
import { rootChanged } from '#lib/utils/root_changes.svelte.ts';

export interface CanvasScale {
	/** Device pixels to a CSS pixel. */
	dpr: number;
	/** CSS pixels to one of the effect's own, the root font size over 16. */
	k: number;
}

/** A change of density, a query on the density now made again each time it stops matching. */
const density = createSubscriber((update) => {
	let query: MediaQueryList | undefined;
	const watch = () => {
		query?.removeEventListener('change', changed);
		query = matchMedia(`(resolution: ${devicePixelRatio || 1}dppx)`);
		query.addEventListener('change', changed);
	};
	const changed = () => {
		watch();
		update();
	};
	watch();
	return () => query?.removeEventListener('change', changed);
});

/** The scale now. Reactive, in an effect. */
export function canvasScale(): CanvasScale {
	density();
	// The root's style sets the font size (a palette or the theme changing it too, which an effect
	// drawing again ignores, as the scale is the same).
	rootChanged();
	return { dpr: devicePixelRatio || 1, k: parseFloat(getComputedStyle(document.documentElement).fontSize) / 16 || 1 };
}

/** Whether two scales differ. */
export const rescaled = (a: CanvasScale, b: CanvasScale): boolean => a.dpr !== b.dpr || a.k !== b.k;
