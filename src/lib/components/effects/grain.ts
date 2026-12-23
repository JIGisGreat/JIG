/* Grain (docs/editors/window/backgrounds.md#how-theyre-drawn): a film's specks in the canvas's
   colour, each as strong as chance has it, still, or moving as film's does, a new grain some 24
   times a second. Drawn from a few tiles of noise made once, the opacity the canvas's own.
   `BGGrain.svelte` shows it in the window, a published page's script on a site. */

import { sameScale, type Host, type Running } from './host.ts';

export interface GrainSettings {
	/** A speck's size. */
	size: string;
	/** A new grain many times a second, as film's, or one that stays. */
	moving: boolean;
}

/** A speck's width, in pixels at Resolution Scale 1. */
const SPECK: Record<string, number> = { sm: 1, md: 2, lg: 3 };
/** A tile's specks across, and how many tiles there are to take turns. */
const TILE = 128;
const TILES = 6;
/** How often moving grain changes, a second. */
const RATE = 24;

/** A tile of noise: black specks, each its own strength, faint ones more often. */
function noise(): HTMLCanvasElement {
	const tile = document.createElement('canvas');
	tile.width = tile.height = TILE;
	const c = tile.getContext('2d')!;
	const img = c.createImageData(TILE, TILE);
	for (let i = 3; i < img.data.length; i += 4) img.data[i] = Math.random() ** 2 * 255;
	c.putImageData(img, 0, 0);
	return tile;
}

export function grain(host: Host<GrainSettings>): Running | null {
	const { el, settings, calm } = host;
	const ctx = el.getContext('2d');
	if (!ctx) return null;
	let at = host.at;
	const tiles = Array.from({ length: TILES }, () => ctx.createPattern(noise(), 'repeat')!);
	let frame = 0, shown = -1, ink = '';
	let pending = 0;
	let later: ReturnType<typeof setTimeout> | undefined;

	function resize() {
		el.width = Math.round(el.clientWidth * at.dpr);
		el.height = Math.round(el.clientHeight * at.dpr);
		shown = -1;
		kick();
	}

	function draw() {
		// A speck grows with Resolution Scale (E77).
		const speck = (SPECK[settings().size] ?? 2) * at.dpr * at.k;
		ctx!.setTransform(1, 0, 0, 1, 0, 0);
		ctx!.globalCompositeOperation = 'copy';
		ctx!.imageSmoothingEnabled = false;
		// A tile at random, from a place in it at random, so the turns don't show.
		const ox = Math.floor(Math.random() * TILE), oy = Math.floor(Math.random() * TILE);
		ctx!.setTransform(speck, 0, 0, speck, -ox * speck, -oy * speck);
		ctx!.fillStyle = tiles[Math.floor(Math.random() * TILES)];
		ctx!.fillRect(ox, oy, el.width / speck + 1, el.height / speck + 1);
		// The specks in the ink, as strong as they are.
		ctx!.setTransform(1, 0, 0, 1, 0, 0);
		ctx!.globalCompositeOperation = 'source-in';
		ctx!.fillStyle = ink;
		ctx!.fillRect(0, 0, el.width, el.height);
		ctx!.globalCompositeOperation = 'source-over';
	}

	function tick(now: number) {
		pending = 0;
		clearTimeout(later);
		const moves = settings().moving && !calm();
		const turn = moves ? Math.floor(now / 1000 * RATE) : 0;
		// A new grain each turn, or when the ink has changed (the theme's, say).
		const was = ink;
		if (turn !== shown || !moves || frame % 30 === 0 || !ink) ink = getComputedStyle(el).color;
		if (turn !== shown || ink !== was) { shown = turn; draw(); }
		frame++;
		if (moves) pending = requestAnimationFrame(tick);
		// Still, it only looks at the ink now and then.
		else if (!calm()) later = setTimeout(kick, 1000);
	}

	function kick() {
		if (!pending) pending = requestAnimationFrame(tick);
	}

	const seen = new ResizeObserver(resize);
	seen.observe(el);
	resize();

	return {
		changed() {
			shown = -1;
			kick();
		},
		woken: kick,
		rescaled(now) {
			if (!sameScale(now, at)) { at = now; resize(); }
		},
		stop() {
			cancelAnimationFrame(pending);
			clearTimeout(later);
			seen.disconnect();
		}
	};
}
