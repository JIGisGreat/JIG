/* Which of a canvas's windows near the view are drawn (docs/editors/window/canvases.md).
   Those in view are drawn at once; those only near it, which a pan brings in, are drawn one a
   frame, so a pan that brings several near draws their editors over several frames rather than
   all in one, most of panning's slowest frames before (E118). Once drawn, a window stays drawn
   while it's near. Made while the canvas's component sets up, whose effect it keeps. */

import { untrack } from 'svelte';
import type { CanvasWindow } from '../layout.svelte.ts';

export class NearWindows {
	/** The ids of the windows near the view that are drawn. */
	#drawn = $state.raw(new Set<string>());
	#frame = 0;
	#near: () => CanvasWindow[];
	#now: (win: CanvasWindow) => boolean;

	/** The windows to draw, in `near`'s order. */
	readonly shown = $derived.by(() => this.#near().filter((win) => this.#drawn.has(win.id) || this.#now(win)));

	/** `near` the windows in view or near it, `now` whether one is drawn at once (in view). */
	constructor(near: () => CanvasWindow[], now: (win: CanvasWindow) => boolean) {
		this.#near = near;
		this.#now = now;
		$effect(() => {
			const near = this.#near();
			const ids = new Set(near.map((win) => win.id));
			const was = untrack(() => this.#drawn);
			const kept = new Set([...was].filter((id) => ids.has(id)));
			for (const win of near) if (this.#now(win)) kept.add(win.id);
			if (kept.size !== was.size || [...kept].some((id) => !was.has(id))) this.#drawn = kept;
			if (!this.#frame && near.some((win) => !kept.has(win.id))) this.#frame = requestAnimationFrame(this.#next);
		});
		$effect(() => () => cancelAnimationFrame(this.#frame));
	}

	/** One more of those near, the next frame another, until all are drawn. */
	#next = () => {
		this.#frame = 0;
		const near = this.#near();
		const win = near.find((w) => !this.#drawn.has(w.id));
		if (!win) return;
		this.#drawn = new Set([...this.#drawn, win.id]);
		if (near.some((w) => !this.#drawn.has(w.id))) this.#frame = requestAnimationFrame(this.#next);
	};
}
