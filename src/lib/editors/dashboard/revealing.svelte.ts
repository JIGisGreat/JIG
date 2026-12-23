/* A placement just placed, scrolled to and outlined a moment wherever it landed
   (docs/editors/dashboard/dashboards.md#layout): one placed below the fold was otherwise placed
   without a sign. The grid (DashboardGrid.svelte) follows it in an effect. */

import { reduced } from '#lib/components/motion.svelte.ts';

const OUTLINE_MS = 2500;

export class Revealing {
	/** The placement outlined now. */
	flashed = $state('');
	#done = '';

	/** Scroll `grid` to placement `id` once it's drawn, and outline it a moment; once for each. */
	follow(grid: HTMLElement | undefined, id: string | null): void {
		const el = id && id !== this.#done ? grid?.querySelector<HTMLElement>(`[data-placement="${id}"]`) : null;
		if (!el || !id) return;
		this.#done = id;
		el.scrollIntoView(reduced() ? { block: 'nearest', behavior: 'auto' } : { block: 'nearest', behavior: 'smooth' });
		this.flashed = id;
		setTimeout(() => {
			if (this.flashed === id) this.flashed = '';
		}, OUTLINE_MS);
	}
}
