/* Falling Code (docs/editors/window/backgrounds.md#how-theyre-drawn): columns of characters
   falling, the leading one brightest and the rest fading behind it, now and then changing as they
   fall. The characters are digits, letters, symbols, icons or a text of the user's own, any of them
   together; the text reads down each column in order. Drawn in the canvas's colour and font, the
   opacity the canvas's own; still, they're drawn once. `BGCode.svelte` shows it in the window, a
   published page's script on a site. */

import { sameScale, fit, since, type Host, type Running } from './host.ts';

export type Characters = 'digits' | 'letters' | 'symbols' | 'icons' | 'text';

export interface CodeSettings {
	size: string;
	speed: 'slow' | 'normal' | 'fast';
	amount: 'sparse' | 'normal' | 'dense';
	/** Which characters fall, any of them together. */
	characters: Characters[];
	/** The text of the user's own that falls when `text` is one of the characters. */
	text: string;
}

/** A character, or an icon by its place in `ICONS`. */
type Glyph = string | number;

interface Drop {
	/** Its column, and the row its leading character is in, a fraction while between rows. */
	column: number;
	head: number;
	/** Rows a second. */
	pace: number;
	/** How many characters it trails. */
	length: number;
	/** What's in each row it's passed. */
	glyphs: Glyph[];
	/** Where it is in the user's text. */
	cursor: number;
}

/** A row's height and a column's width, in pixels at Resolution Scale 1. */
const CELL: Record<string, number> = { sm: 12, md: 16, lg: 22 };
/** Rows a second, before each drop's own pace. */
const PACE = { slow: 4, normal: 8, fast: 16 };
/** Drops for each column. */
const DENSITY = { sparse: 0.3, normal: 0.6, dense: 1 };
/** How often a character in a trail changes, a second, for each drop. */
const CHANGES = 2;
const SETS: Record<Exclude<Characters, 'icons' | 'text'>, string> = {
	digits: '0123456789',
	letters: 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
	symbols: '+-*/=<>{}[]()#$%&@!?;:~^|_\\'
};
/** The icons that fall, Lucide's. */
export const ICONS = [
	'code', 'terminal', 'cpu', 'binary', 'braces', 'hash', 'zap', 'database', 'cloud', 'lock',
	'key', 'bug', 'git-branch', 'wifi', 'globe', 'star', 'heart', 'sparkles', 'moon', 'sun',
	'music', 'leaf', 'flame', 'atom', 'rocket', 'eye', 'bot'
].map((n) => `lucide:${n}`);

const any = <T>(list: readonly T[] | string): T => list[Math.floor(Math.random() * list.length)] as T;

export function code(host: Host<CodeSettings>): Running | null {
	const { el, settings, calm } = host;
	const ctx = el.getContext('2d');
	if (!ctx) return null;
	let at = host.at;
	let drops: Drop[] = [];
	let w = 0, h = 0, columns = 0, rows = 0, frame = 0, last = 0, pending = 0;
	let ink = '', font = '';
	/** The size it was laid out for. */
	let sized = '';
	/** The icons drawn in the ink, made again when it changes. */
	let icons: HTMLImageElement[] = [];
	let iconInk = '';
	/** The whole canvas to draw again (a size, a setting, the ink), or only the columns where
	    something moved to another row or changed: most frames, a few. */
	let moved = true;
	const dirty = new Set<number>();

	/** What falls next in a drop: from any set checked, the text in order; a change to a
	    character already fallen never takes the text's, so its words stay whole. */
	function glyph(d: Drop, change = false): Glyph | null {
		const { text, characters } = settings();
		const own = text.trim() ? text : '';
		const sets = characters.filter((c) => (c !== 'text' || (own && !change)));
		if (!sets.length) return change ? null : any(SETS.digits);
		const set = any(sets);
		if (set === 'text') return own[d.cursor++ % own.length];
		if (set === 'icons') return Math.floor(Math.random() * ICONS.length);
		return any(SETS[set]);
	}

	/** A drop at the top of a column, or anywhere down it when the area is first filled. */
	function drop(anywhere: boolean): Drop {
		const length = 6 + Math.floor(Math.random() * 18);
		const d: Drop = {
			column: Math.floor(Math.random() * columns),
			head: anywhere ? Math.random() * (rows + length) : -Math.random() * rows * 0.5,
			pace: PACE[settings().speed] * (0.6 + Math.random() * 0.8),
			length,
			glyphs: [],
			cursor: Math.floor(Math.random() * 64)
		};
		for (let r = Math.max(0, Math.floor(d.head) - length); r <= Math.floor(d.head); r++) d.glyphs[r] = glyph(d) ?? '';
		return d;
	}

	function resize() {
		({ w, h } = fit(el, ctx!, at));
		sized = settings().size;
		const cell = CELL[sized] ?? 16;
		columns = Math.max(1, Math.ceil(w / cell));
		rows = Math.max(1, Math.ceil(h / cell));
		drops = [];
		last = 0;
		kick();
	}

	function step(dt: number) {
		const { amount, speed } = settings();
		const want = Math.round(columns * DENSITY[amount]);
		if (drops.length !== want) moved = true;
		while (drops.length < want) drops.push(drop(drops.length === 0 || last === 0));
		if (drops.length > want) drops.length = want;
		const pace = PACE[speed];
		for (let i = 0; i < drops.length; i++) {
			const d = drops[i];
			if (dt && Math.abs(d.pace / pace - 1) > 0.5) d.pace = pace * (0.6 + Math.random() * 0.8);
			const before = Math.floor(d.head);
			d.head += d.pace * dt;
			if (Math.floor(d.head) !== before) dirty.add(d.column);
			for (let r = before + 1; r <= Math.floor(d.head); r++) if (r >= 0) d.glyphs[r] = glyph(d) ?? '';
			if (Math.random() < CHANGES * dt) {
				const r = Math.floor(d.head) - 1 - Math.floor(Math.random() * (d.length - 1));
				const g = r >= 0 && r in d.glyphs ? glyph(d, true) : null;
				if (g !== null) { d.glyphs[r] = g; dirty.add(d.column); }
			}
			// Gone past the bottom: another at the top of a column.
			if (d.head - d.length > rows) { dirty.add(d.column); drops[i] = drop(false); dirty.add(drops[i].column); }
		}
	}

	function paint() {
		if (!ink || frame % 30 === 0 || calm()) {
			const style = getComputedStyle(el);
			if (style.color !== ink || style.fontFamily !== font) moved = true;
			ink = style.color;
			font = style.fontFamily;
		}
		if (!moved && !dirty.size) return;
		if (settings().characters.includes('icons') && iconInk !== ink) {
			iconInk = ink;
			icons = ICONS.map((n) => {
				const img = new Image();
				const svg = host.icon?.(n, ink);
				if (svg) img.src = `data:image/svg+xml,${encodeURIComponent(svg)}`;
				img.onload = kick;
				return img;
			});
		}
		const cell = CELL[sized] ?? 16;
		const gap = cell * 0.15;
		// Every column, or those changed, each cleared and its drops drawn again.
		if (moved) ctx!.clearRect(0, 0, w, h);
		else for (const c of dirty) ctx!.clearRect(c * cell, 0, cell, h);
		ctx!.fillStyle = ink;
		ctx!.font = `${Math.round(cell * 0.9)}px ${font}`;
		ctx!.textAlign = 'center';
		ctx!.textBaseline = 'middle';
		for (const d of drops) {
			if (!moved && !dirty.has(d.column)) continue;
			const x = d.column * cell + cell / 2;
			const top = Math.floor(d.head);
			for (let k = 0; k < d.length; k++) {
				const r = top - k;
				if (r < 0) break;
				if (r >= rows) continue;
				const g = d.glyphs[r];
				if (g === undefined || g === '' || g === ' ') continue;
				// The leading one brightest, the rest fading behind it.
				ctx!.globalAlpha = k === 0 ? 1 : 0.6 * (1 - k / d.length);
				const y = r * cell + cell / 2;
				if (typeof g === 'string') ctx!.fillText(g, x, y);
				else if (icons[g]?.complete && icons[g].naturalWidth) ctx!.drawImage(icons[g], x - cell / 2 + gap, y - cell / 2 + gap, cell - gap * 2, cell - gap * 2);
			}
		}
		ctx!.globalAlpha = 1;
		moved = false;
		dirty.clear();
	}

	function tick(now: number) {
		pending = 0;
		const dt = since(last, now, calm());
		step(dt);
		last = calm() ? 0 : now;
		paint();
		frame++;
		if (!calm()) pending = requestAnimationFrame(tick);
	}

	/** Drawn again next frame, for a reason from outside: a size, a setting, an icon loaded. */
	function kick() {
		moved = true;
		if (!pending) pending = requestAnimationFrame(tick);
	}

	const seen = new ResizeObserver(resize);
	seen.observe(el);
	resize();

	return {
		// Laid out again for another size; otherwise filled again while still, as nothing falls,
		// and while moving, new characters fall from the top rather than every column changing.
		changed() {
			if (settings().size !== sized) return resize();
			iconInk = '';
			if (calm()) drops = [];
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
