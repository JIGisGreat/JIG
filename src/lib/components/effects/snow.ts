/* Snow (docs/editors/window/backgrounds.md#how-theyre-drawn): flakes drifting down, each swaying as
   it falls, the larger nearer and faster, blown sideways when there's wind, gusting now and then.
   Drawn in the canvas's colour, the opacity the canvas's own; still, they're drawn once.
   `BGSnow.svelte` shows it in the window, a published page's script on a site. */

import { fit, sameScale, since, type Host, type Running } from './host.ts';

export interface SnowSettings {
	size: string;
	speed: 'slow' | 'normal' | 'fast';
	amount: 'sparse' | 'normal' | 'dense';
	wind: 'none' | 'left' | 'right';
}

interface Flake {
	x: number;
	y: number;
	/** Its size against the one given; the larger fall faster and show stronger, as nearer. */
	scale: number;
	/** Where it is in its sway, and how fast and far it sways. */
	phase: number;
	sway: number;
	reach: number;
}

/** A flake's radius, in pixels at Resolution Scale 1. */
const RADIUS: Record<string, number> = { sm: 1.5, md: 2.5, lg: 4 };
/** Pixels a second a flake of the size given falls. */
const PACE = { slow: 18, normal: 36, fast: 72 };
/** Flakes per 100,000 square pixels, and the most in any box. */
const DENSITY = { sparse: 4, normal: 9, dense: 18 };
const MOST = 400;
/** The wind's push against the fall, and a gust's against the wind. */
const BLOW = { none: 0, left: -0.8, right: 0.8 };
const GUST = 0.5;

function flake(w: number, h: number, anywhere: boolean): Flake {
	return {
		x: Math.random() * w,
		y: anywhere ? Math.random() * h : -10,
		// Far ones, small, more often than near.
		scale: 0.4 + Math.random() ** 2 * 1.2,
		phase: Math.random() * Math.PI * 2,
		sway: 0.5 + Math.random(),
		reach: 6 + Math.random() * 14
	};
}

export function snow(host: Host<SnowSettings>): Running | null {
	const { el, settings, calm } = host;
	const ctx = el.getContext('2d');
	if (!ctx) return null;
	let at = host.at;
	let flakes: Flake[] = [];
	let w = 0, h = 0, frame = 0, last = 0, time = 0, ink = '';
	let pending = 0;

	function resize() {
		({ w, h } = fit(el, ctx!, at));
		for (const f of flakes) { f.x = Math.min(f.x, w); f.y = Math.min(f.y, h); }
		kick();
	}

	function step(dt: number) {
		const { amount, speed, wind } = settings();
		const want = Math.min(MOST, Math.round((w * h / 100_000) * DENSITY[amount]));
		while (flakes.length < want) flakes.push(flake(w, h, true));
		if (flakes.length > want) flakes.length = want;
		time += dt;
		const pace = PACE[speed];
		// The wind rises and falls slowly, the same for every flake.
		const blow = BLOW[wind] * (1 + GUST * Math.sin(time * 0.4) * Math.sin(time * 0.17));
		const pad = 20;
		for (const f of flakes) {
			f.phase += f.sway * dt;
			f.y += pace * f.scale * dt;
			f.x += pace * f.scale * blow * dt;
			if (f.y > h + pad) { Object.assign(f, flake(w, h, false)); f.y = -pad; }
			if (f.x < -pad) f.x += w + pad * 2; else if (f.x > w + pad) f.x -= w + pad * 2;
		}
	}

	function draw() {
		if (!ink || frame % 30 === 0 || calm()) ink = getComputedStyle(el).color;
		ctx!.clearRect(0, 0, w, h);
		ctx!.fillStyle = ink;
		const r = RADIUS[settings().size] ?? 2.5;
		// Two strengths, a path each: far flakes fainter than near.
		for (const near of [false, true]) {
			ctx!.globalAlpha = near ? 1 : 0.55;
			ctx!.beginPath();
			for (const f of flakes) {
				if ((f.scale >= 0.9) !== near) continue;
				const x = f.x + Math.sin(f.phase) * f.reach * f.scale;
				const fr = r * f.scale;
				ctx!.moveTo(x + fr, f.y);
				ctx!.arc(x, f.y, fr, 0, Math.PI * 2);
			}
			ctx!.fill();
		}
		ctx!.globalAlpha = 1;
	}

	function tick(now: number) {
		pending = 0;
		const dt = since(last, now, calm());
		last = now;
		step(dt);
		draw();
		frame++;
		if (!calm()) pending = requestAnimationFrame(tick);
		else last = 0;
	}

	function kick() {
		if (!pending) pending = requestAnimationFrame(tick);
	}

	const seen = new ResizeObserver(resize);
	seen.observe(el);
	resize();

	return {
		changed: kick,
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
