/* Particles (docs/editors/window/backgrounds.md#how-theyre-drawn): points drifting, joined by lines
   when near, that can follow the pointer or move away from it while it's over the box, as strongly
   as asked; each the size given, or one of its own around it. Drawn in the canvas's colour, the
   opacity the canvas's own; still, they're drawn once. `BGParticles.svelte` shows it in the window,
   a published page's script on a site. */

import { fit, sameScale, since, type Host, type Running } from './host.ts';

export interface ParticlesSettings {
	size: string;
	speed: 'slow' | 'normal' | 'fast';
	amount: 'sparse' | 'normal' | 'dense';
	/** What the pointer does while it's over the box. */
	pointer: 'none' | 'attract' | 'repel';
	/** How far the pointer reaches and how hard it pulls or pushes, 0–100. */
	strength: number;
	/** Each point a size of its own, from under half the size given to nearly twice it. */
	varied: boolean;
	/** Join points that are near each other. */
	lines: boolean;
}

interface Point {
	x: number;
	y: number;
	/** Its drift, a direction scaled by its own pace. */
	vx: number;
	vy: number;
	/** What the pointer adds, fading once it's gone. */
	px: number;
	py: number;
	/** Its size against the one given: 1 unless sizes are random. */
	scale: number;
}

/** A point's radius, and how near two are joined, in pixels at Resolution Scale 1. */
const RADIUS: Record<string, number> = { sm: 1, md: 1.5, lg: 2.5 };
const REACH: Record<string, number> = { sm: 80, md: 110, lg: 150 };
/** Pixels a second. */
const PACE = { slow: 8, normal: 20, fast: 50 };
/** Points per 100,000 square pixels, and the most in any box, as lines cost their square. */
const DENSITY = { sparse: 3, normal: 6, dense: 12 };
const MOST = 160;
/** How near the pointer reaches (pixels) and how hard it pulls or pushes (pixels a second²),
    for each step of Strength. */
const REACH_BASE = 60;
const REACH_STEP = 3;
const PULL_STEP = 30;
/** Lines are drawn in a few strengths, a path each, rather than one stroke each. */
const SHADES = 4;

function point(w: number, h: number): Point {
	const a = Math.random() * Math.PI * 2;
	const pace = 0.5 + Math.random();
	return {
		x: Math.random() * w, y: Math.random() * h, vx: Math.cos(a) * pace, vy: Math.sin(a) * pace, px: 0, py: 0,
		// Small ones more often than large, as dust is.
		scale: 0.4 + Math.random() ** 2 * 1.4
	};
}

export function particles(host: Host<ParticlesSettings>): Running | null {
	const { el, settings, calm } = host;
	const ctx = el.getContext('2d');
	if (!ctx) return null;
	let at = host.at;
	let points: Point[] = [];
	let w = 0, h = 0, frame = 0, last = 0, ink = '';
	let pending = 0;
	/** Where the pointer is in the window, or null when it's left. */
	let mouse: { x: number; y: number } | null = null;

	function resize() {
		({ w, h } = fit(el, ctx!, at));
		for (const p of points) { p.x = Math.min(p.x, w); p.y = Math.min(p.y, h); }
		kick();
	}

	function step(dt: number) {
		const { amount, pointer, speed, size, strength } = settings();
		const want = Math.min(MOST, Math.round((w * h / 100_000) * DENSITY[amount]));
		while (points.length < want) points.push(point(w, h));
		if (points.length > want) points.length = want;

		let m: { x: number; y: number } | null = null;
		if (pointer !== 'none' && mouse) {
			// In the box's own pixels: a canvas window's zoom draws it larger or smaller than
			// it's laid out (`utils/drawn_scale.ts`).
			const rect = el.getBoundingClientRect();
			const scale = w ? rect.width / w : 1;
			m = { x: (mouse.x - rect.left) / scale, y: (mouse.y - rect.top) / scale };
		}
		const near = m && m.x >= 0 && m.y >= 0 && m.x <= w && m.y <= h ? m : null;
		const sign = pointer === 'attract' ? 1 : -1;
		const fade = Math.exp(-3 * dt);
		const pace = PACE[speed];
		const pad = REACH[size] ?? 110;
		const reach = REACH_BASE + strength * REACH_STEP;
		const pull = strength * PULL_STEP;

		for (const p of points) {
			if (near) {
				const dx = near.x - p.x, dy = near.y - p.y;
				const d = Math.hypot(dx, dy);
				// Drawn in to a ring round the pointer rather than onto it.
				const pulled = sign > 0 ? d > reach * 0.3 : d > 1;
				if (d < reach && pulled) {
					const f = (1 - d / reach) * pull * dt * sign;
					p.px += (dx / d) * f;
					p.py += (dy / d) * f;
				}
			}
			p.px *= fade;
			p.py *= fade;
			p.x += (p.vx * pace + p.px) * dt;
			p.y += (p.vy * pace + p.py) * dt;
			// Off one side, back on the other, a line's length out so lines don't pop.
			if (p.x < -pad) p.x += w + pad * 2; else if (p.x > w + pad) p.x -= w + pad * 2;
			if (p.y < -pad) p.y += h + pad * 2; else if (p.y > h + pad) p.y -= h + pad * 2;
		}
	}

	function draw() {
		const { size, varied, lines } = settings();
		if (!ink || frame % 30 === 0 || calm()) ink = getComputedStyle(el).color;
		ctx!.clearRect(0, 0, w, h);
		ctx!.fillStyle = ink;
		ctx!.strokeStyle = ink;
		ctx!.globalAlpha = 1;
		const r = RADIUS[size] ?? 1.5;
		ctx!.beginPath();
		for (const p of points) {
			const pr = varied ? r * p.scale : r;
			ctx!.moveTo(p.x + pr, p.y);
			ctx!.arc(p.x, p.y, pr, 0, Math.PI * 2);
		}
		ctx!.fill();
		if (!lines) return;

		const reach = REACH[size] ?? 110;
		const shades: Path2D[] = Array.from({ length: SHADES }, () => new Path2D());
		ctx!.lineWidth = 1;
		for (let i = 0; i < points.length; i++) {
			const a = points[i];
			for (let j = i + 1; j < points.length; j++) {
				const b = points[j];
				const dx = a.x - b.x, dy = a.y - b.y;
				const d2 = dx * dx + dy * dy;
				if (d2 >= reach * reach) continue;
				const s = Math.min(SHADES - 1, Math.floor((1 - Math.sqrt(d2) / reach) * SHADES));
				shades[s].moveTo(a.x, a.y);
				shades[s].lineTo(b.x, b.y);
			}
		}
		shades.forEach((path, s) => {
			ctx!.globalAlpha = ((s + 1) / SHADES) * 0.6;
			ctx!.stroke(path);
		});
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

	const moved = (e: PointerEvent) => { mouse = { x: e.clientX, y: e.clientY }; };
	const left = () => { mouse = null; };
	const seen = new ResizeObserver(resize);
	seen.observe(el);
	window.addEventListener('pointermove', moved, { passive: true });
	document.documentElement.addEventListener('pointerleave', left);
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
			window.removeEventListener('pointermove', moved);
			document.documentElement.removeEventListener('pointerleave', left);
		}
	};
}
