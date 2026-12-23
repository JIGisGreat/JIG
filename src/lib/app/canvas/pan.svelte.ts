/* Panning a canvas (docs/editors/window/canvases.md): a middle drag on empty space, or a
   drag anywhere with Space held, as Miro's. Over a window the middle button is its editor's (the
   node editor pans with it), unless Ctrl is held, as Ctrl and the wheel zoom there (aa53). */

interface PanHost {
	el: () => HTMLElement | undefined;
	/** Over a window's editors. */
	inWindow: (target: EventTarget | null) => boolean;
	/** Move the view by a drag's pixels. */
	by: (dx: number, dy: number) => void;
}

export class Pan {
	/** Space is held, so a drag pans. */
	space = $state(false);
	#drag = $state<{ id: number; last: { x: number; y: number } } | null>(null);
	#host: PanHost;

	constructor(host: PanHost) {
		this.#host = host;
	}

	get panning(): boolean {
		return !!this.#drag;
	}

	/** A press; true if it pans. */
	down(e: PointerEvent): boolean {
		const by_space = e.button === 0 && this.space;
		const by_middle = e.button === 1 && (e.ctrlKey || e.metaKey || !this.#host.inWindow(e.target));
		if (!by_space && !by_middle) return false;
		e.preventDefault();
		e.stopPropagation();
		this.#host.el()?.setPointerCapture(e.pointerId);
		this.#drag = { id: e.pointerId, last: { x: e.clientX, y: e.clientY } };
		return true;
	}

	move(e: PointerEvent): void {
		const d = this.#drag;
		if (!d || e.pointerId !== d.id) return;
		const dx = e.clientX - d.last.x;
		const dy = e.clientY - d.last.y;
		d.last = { x: e.clientX, y: e.clientY };
		this.#host.by(dx, dy);
	}

	up(e: PointerEvent): void {
		if (!this.#drag || e.pointerId !== this.#drag.id) return;
		this.#drag = null;
		this.#host.el()?.releasePointerCapture(e.pointerId);
	}
}
