/* The area remembers its view of each workflow and group (as Blender remembers a view per node
   tree), as the graph point at the canvas's centre and the zoom, so the view survives the area
   being resized or split. */

import type { Viewport } from '@xyflow/svelte';
import type { Canvas } from './placing.ts';

const MAX_VIEWS = 30;

export class Views {
	private c: Canvas;
	/** What's on the canvas hasn't been shown its view yet. */
	private pending = $state(true);
	private shown: string | null = null;

	/** Made while the canvas sets up: when a graph comes onto it (at first, or entering or
	    leaving a group), its remembered view is shown, or `frame` frames it, once every node has
	    been measured. (Svelte Flow's own initial fit can run before that, and its initial
	    viewport after `oninit`.) */
	constructor(c: Canvas, frame: () => void) {
		this.c = c;
		$effect(() => {
			if (!this.pending) return;
			if (c.editor.nodes.some((n) => !n.measured?.width)) return;
			this.pending = false;
			// Not once the canvas has gone meanwhile (its window taken off the page at sign-out):
			// Svelte Flow's state would be read after it was destroyed.
			requestAnimationFrame(() => c.root()?.isConnected && (this.restore() || frame()));
		});
		$effect(() => {
			const key = this.key();
			if (key === this.shown) return;
			const first = this.shown === null;
			this.shown = key;
			if (!first) this.pending = true;
		});
	}

	private key(): string {
		return `${this.c.wf.id}:${this.c.editor.path.map((p) => p.instance ?? '').join('/')}`;
	}

	save(vp: Viewport): void {
		const { space } = this.c;
		const r = this.size();
		if (!r) return;
		const views = { ...(space.views ?? {}) };
		delete views[this.key()];
		// The zoom without a canvas window's, which Svelte Flow's includes.
		views[this.key()] = { x: (r.width / 2 - vp.x) / vp.zoom, y: (r.height / 2 - vp.y) / vp.zoom, zoom: vp.zoom / this.c.scale() };
		const keys = Object.keys(views);
		for (const k of keys.slice(0, Math.max(0, keys.length - MAX_VIEWS))) delete views[k];
		space.views = views;
	}

	/** Show the remembered view of what's on the canvas; false if there is none. */
	private restore(): boolean {
		const v = this.c.space.views?.[this.key()];
		const r = this.size();
		if (!v || !r) return false;
		const zoom = v.zoom * this.c.scale();
		this.c.flow.setViewport({ x: r.width / 2 - v.x * zoom, y: r.height / 2 - v.y * zoom, zoom });
		return true;
	}

	/** The canvas's size as Svelte Flow lays it out, which a canvas window's scale doesn't change. */
	private size(): { width: number; height: number } | null {
		const root = this.c.root();
		return root?.clientWidth ? { width: root.clientWidth, height: root.clientHeight } : null;
	}
}
