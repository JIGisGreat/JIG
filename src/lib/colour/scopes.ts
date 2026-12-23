/* Scopes of a picture as the view shows it (docs/editors/video-player.md#scopes), as Blender's
   Sequencer Preview draws them: a Histogram of red, green, blue and luma; a Waveform, each
   column's luma from bottom to top; and a Vectorscope, each pixel's colour by its Cb and Cr. They're
   counted from a small copy of the frame (the canvas's drawing of it), its sRGB bytes made
   linear and put through the area's view transform first, so they match what's shown. Luma and
   chroma are Rec. 709's. No runes or page, so it's tested on its own (`scopes.test.ts`). */

import { displayed, toLinear, type RGB, type ViewSettings } from './view-transform.ts';

export interface Scopes {
	/** 256 bins each, of the display's values. */
	histogram: { r: Uint32Array; g: Uint32Array; b: Uint32Array; luma: Uint32Array };
	/** `cols` × `rows` counts, row 0 the top (luma 1). */
	waveform: Uint32Array;
	cols: number;
	rows: number;
	/** `size` × `size` counts, Cb along and Cr up from the centre, row 0 the top. */
	vectorscope: Uint32Array;
	size: number;
}

const LUMA: RGB = [0.2126, 0.7152, 0.0722];

/** A byte's linear value, worked out once. */
const LINEAR = Float64Array.from({ length: 256 }, (_, i) => toLinear(i / 255));

/** Each channel's shown value for each byte, for the views that work a channel at a time
    (Standard and Raw); AgX mixes them, so it's worked out a pixel at a time. */
function channelTable(s: ViewSettings): Uint8Array | null {
	if (s.view === 'agx') return null;
	return Uint8Array.from(LINEAR, (l) => Math.round(displayed([l, l, l], s)[0] * 255));
}

/** A picture's RGBA bytes (sRGB, as a canvas reads them) as the view shows them, RGB a pixel. */
export function shownBytes(rgba: Uint8ClampedArray, s: ViewSettings): Uint8Array {
	const n = rgba.length / 4;
	const out = new Uint8Array(n * 3);
	const table = channelTable(s);
	for (let i = 0; i < n; i++) {
		const r = rgba[i * 4], g = rgba[i * 4 + 1], b = rgba[i * 4 + 2];
		if (table) {
			out[i * 3] = table[r];
			out[i * 3 + 1] = table[g];
			out[i * 3 + 2] = table[b];
		} else {
			const d = displayed([LINEAR[r], LINEAR[g], LINEAR[b]], s);
			out[i * 3] = Math.round(d[0] * 255);
			out[i * 3 + 1] = Math.round(d[1] * 255);
			out[i * 3 + 2] = Math.round(d[2] * 255);
		}
	}
	return out;
}

/** The three scopes of a picture `width` wide, from its RGBA bytes. */
export function countScopes(rgba: Uint8ClampedArray, width: number, s: ViewSettings, rows = 128, size = 128): Scopes {
	const shown = shownBytes(rgba, s);
	const n = shown.length / 3;
	const histogram = { r: new Uint32Array(256), g: new Uint32Array(256), b: new Uint32Array(256), luma: new Uint32Array(256) };
	const cols = Math.max(1, width);
	const waveform = new Uint32Array(cols * rows);
	const vectorscope = new Uint32Array(size * size);
	for (let i = 0; i < n; i++) {
		const r = shown[i * 3], g = shown[i * 3 + 1], b = shown[i * 3 + 2];
		histogram.r[r]++;
		histogram.g[g]++;
		histogram.b[b]++;
		const y = (LUMA[0] * r + LUMA[1] * g + LUMA[2] * b) / 255;
		histogram.luma[Math.round(y * 255)]++;
		const row = Math.min(rows - 1, Math.round((1 - y) * (rows - 1)));
		waveform[row * cols + (i % cols)]++;
		// Cb and Cr, each from -0.5 to 0.5.
		const cb = (b / 255 - y) / 1.8556;
		const cr = (r / 255 - y) / 1.5748;
		const vx = Math.min(size - 1, Math.max(0, Math.round((cb + 0.5) * (size - 1))));
		const vy = Math.min(size - 1, Math.max(0, Math.round((0.5 - cr) * (size - 1))));
		vectorscope[vy * size + vx]++;
	}
	return { histogram, waveform, cols, rows, vectorscope, size };
}
