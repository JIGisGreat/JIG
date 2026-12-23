/* Rain (docs/editors/window/backgrounds.md#how-theyre-drawn): drops falling, each a streak fading
   in from its tail, that splash as they land. Drawn in the canvas's colour, the opacity the
   canvas's own (a splash twice a streak's); still, the drops hang part of the way down and none
   splash. `BGRain.svelte` shows it in the window, a published page's script on a site. */

import { fit, sameScale, since, type Host, type Running } from './host.ts';

export interface RainSettings {
	size: string;
	speed: 'slow' | 'normal' | 'fast';
	amount: 'sparse' | 'normal' | 'dense';
	splatter: 'on' | 'off';
}

interface Drop {
	/** Its place across, a fraction of the width. */
	left: number;
	/** Seconds a fall and its splash take, and where in it the drop starts. */
	duration: number;
	offset: number;
}

export const DROPS = { sparse: 12, normal: 25, dense: 50 };
/** Seconds a drop takes, and how much more one can. */
const TIME = {
	slow: { base: 4, variation: 2 },
	normal: { base: 2, variation: 1 },
	fast: { base: 0.8, variation: 0.4 }
};
/** A drop's splash's width and its streak's length, in pixels at Resolution Scale 1. */
const DROP: Record<string, { w: number; h: number }> = {
	sm: { w: 8, h: 60 },
	md: { w: 15, h: 120 },
	lg: { w: 22, h: 180 }
};
/** Where in its time a drop lands, fades, and splashes. */
const LANDS = 0.75, FADES = 0.65, SPLASHES = 0.8;

/** Drops spread across, one in each slot, each its own pace. */
function made({ amount, speed }: RainSettings): Drop[] {
	const count = DROPS[amount];
	const { base, variation } = TIME[speed];
	return Array.from({ length: count }, (_, i) => {
		const duration = base + Math.random() * variation;
		return { left: (i + Math.random()) / count, duration, offset: Math.random() * duration };
	});
}

export function rain(host: Host<RainSettings>): Running | null {
	const { el, settings, calm, still } = host;
	const ctx = el.getContext('2d');
	if (!ctx) return null;
	let at = host.at;
	let drops: Drop[] = [];
	/** The amount and speed the drops were made for. */
	let madeFor = '';
	let w = 0, h = 0, frame = 0, last = 0, time = 0, ink = '';
	/** A streak in the ink, its tail clear, made again when the ink or size changes. */
	let streak: HTMLCanvasElement | null = null;
	let streakFor = '';
	let pending = 0;

	function resize() {
		({ w, h } = fit(el, ctx!, at));
		kick();
	}

	function tile(len: number): HTMLCanvasElement {
		const key = `${ink} ${len}`;
		if (streak && streakFor === key) return streak;
		const s = document.createElement('canvas');
		s.width = 1;
		s.height = len;
		const c = s.getContext('2d')!;
		const fade = c.createLinearGradient(0, 0, 0, len);
		fade.addColorStop(0, 'transparent');
		fade.addColorStop(1, ink);
		c.fillStyle = fade;
		c.fillRect(0, 0, 1, len);
		streakFor = key;
		return (streak = s);
	}

	/** Made again as the amount or speed changes, each rain its own. */
	function remake() {
		const s = settings();
		const key = `${s.amount} ${s.speed}`;
		if (key !== madeFor) {
			drops = made(s);
			madeFor = key;
		}
	}

	function draw() {
		const { size, splatter } = settings();
		if (!ink || frame % 30 === 0 || calm()) ink = getComputedStyle(el).color;
		const { w: dw, h: dh } = DROP[size] ?? DROP.md;
		const streaked = tile(dh);
		const hangs = still();
		ctx!.clearRect(0, 0, w, h);
		ctx!.strokeStyle = ink;
		ctx!.lineWidth = 2;
		ctx!.setLineDash([2, 2]);
		for (const d of drops) {
			let t = ((time + d.offset) % d.duration) / d.duration;
			// Still, every drop hangs part of the way down, none splashing.
			if (hangs) t = 0.1 * LANDS + (d.offset / d.duration) * 0.7 * LANDS;
			const x = Math.round(d.left * w);
			if (t < LANDS) {
				// A streak's half strength: the canvas is drawn at twice the opacity given, for
				// the splash's sake.
				const fade = t < FADES || hangs ? 1 : 1 - (t - FADES) / (LANDS - FADES);
				ctx!.globalAlpha = 0.5 * fade;
				const y = (t / LANDS) * (h + 5) - dh;
				ctx!.drawImage(streaked, x, y, 1, dh);
			} else if (splatter === 'on' && !hangs && t >= SPLASHES) {
				// Growing from nothing as it lands, fading as it spreads.
				const k = (t - SPLASHES) / (1 - SPLASHES);
				const grow = k < 0.5 ? k * 2 : 1 + (k - 0.5);
				ctx!.globalAlpha = 1 - k;
				const rx = (dw / 2) * grow, ry = 5 * grow;
				ctx!.beginPath();
				ctx!.ellipse(x, h - ry, rx, ry, 0, Math.PI, Math.PI * 2);
				ctx!.stroke();
			}
		}
		ctx!.globalAlpha = 1;
		ctx!.setLineDash([]);
	}

	function tick(now: number) {
		pending = 0;
		const dt = since(last, now, calm());
		last = calm() ? 0 : now;
		time += dt;
		draw();
		frame++;
		if (!calm()) pending = requestAnimationFrame(tick);
	}

	function kick() {
		if (!pending) pending = requestAnimationFrame(tick);
	}

	const seen = new ResizeObserver(resize);
	seen.observe(el);
	remake();
	resize();

	return {
		changed() {
			remake();
			kick();
		},
		woken: kick,
		rescaled(now) {
			if (!sameScale(now, at)) { at = now; resize(); }
		},
		stop() {
			cancelAnimationFrame(pending);
			seen.disconnect();
		}
	};
}
