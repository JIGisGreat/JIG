/* A sound's waveform drawn as Blender's Video Sequencer draws sound strips
   (docs/editors/sequencer.md#waveforms): the engine's peaks (`/api/media/peaks`), each
   hundredth of a second's lowest, highest and RMS as signed bytes, gathered into a pixel's column
   each, then the peaks drawn faint and the RMS over them stronger, about a line down the middle.
   No runes, so it's tested on its own (`strips.test.ts`). */

/** A sound's peaks: `data` holds lowest, highest and RMS in turn, from -127 to 127. */
export interface Peaks {
	per_second: number;
	data: Int8Array;
}

const FULL = 127;

/** Peaks gathered from samples as they come, as the engine reads a file's: a voice note's as it
    records (docs/editors/file-browser/previews.md#voice-notes), `per_second` bins of samples at
    `rate`. */
export class Gathering {
	private data = new Int8Array(3 * 1024);
	private count = 0;
	private rest = new Float32Array(0);
	private readonly bin: number;
	readonly per_second: number;

	constructor(rate: number, per_second = 100) {
		this.per_second = per_second;
		this.bin = Math.max(1, Math.round(rate / per_second));
	}

	/** Seconds gathered, in whole bins. */
	get seconds(): number {
		return this.count / this.per_second;
	}

	push(samples: Float32Array): void {
		const all = new Float32Array(this.rest.length + samples.length);
		all.set(this.rest);
		all.set(samples, this.rest.length);
		let at = 0;
		for (; at + this.bin <= all.length; at += this.bin) {
			let low = 1;
			let high = -1;
			let squares = 0;
			for (let i = at; i < at + this.bin; i++) {
				low = Math.min(low, all[i]);
				high = Math.max(high, all[i]);
				squares += all[i] * all[i];
			}
			if ((this.count + 1) * 3 > this.data.length) {
				const more = new Int8Array(this.data.length * 2);
				more.set(this.data);
				this.data = more;
			}
			const byte = (v: number) => Math.round(Math.max(-1, Math.min(1, v)) * FULL);
			this.data.set([byte(low), byte(high), byte(Math.sqrt(squares / this.bin))], this.count++ * 3);
		}
		this.rest = all.slice(at);
	}

	/** What's gathered so far, as `columns` takes it. */
	get peaks(): Peaks {
		return { per_second: this.per_second, data: this.data.subarray(0, this.count * 3) };
	}
}

/** `n` columns from `from` seconds into the sound, `per` seconds each: each one's lowest,
    highest and RMS from -1 to 1, in turn; a column past either end of the sound is NaN. */
export function columns(p: Peaks, from: number, per: number, n: number): Float32Array {
	const out = new Float32Array(n * 3).fill(Number.NaN);
	const bins = Math.floor(p.data.length / 3);
	for (let i = 0; i < n; i++) {
		const a = Math.floor((from + i * per) * p.per_second);
		const b = Math.max(a + 1, Math.floor((from + (i + 1) * per) * p.per_second));
		const lo = Math.max(0, a);
		const hi = Math.min(bins, b);
		if (hi <= lo) continue;
		let low = FULL;
		let high = -FULL;
		let squares = 0;
		for (let k = lo; k < hi; k++) {
			low = Math.min(low, p.data[k * 3]);
			high = Math.max(high, p.data[k * 3 + 1]);
			squares += p.data[k * 3 + 2] ** 2;
		}
		out[i * 3] = low / FULL;
		out[i * 3 + 1] = high / FULL;
		out[i * 3 + 2] = Math.sqrt(squares / (hi - lo)) / FULL;
	}
	return out;
}

/** Columns drawn on a canvas `height` high, a pixel wide each, louder by `gain` (a strip's
    Volume) but never past its edges, in `colour`: the peaks faint, the RMS stronger. */
export function drawWave(ctx: CanvasRenderingContext2D, cols: Float32Array, height: number, colour: string, gain = 1): void {
	const mid = height / 2;
	const y = (v: number) => mid - Math.max(-1, Math.min(1, v * gain)) * mid;
	ctx.fillStyle = colour;
	for (const [alpha, rms] of [[0.45, false], [0.8, true]] as const) {
		ctx.globalAlpha = alpha;
		ctx.beginPath();
		for (let i = 0; i < cols.length / 3; i++) {
			const low = cols[i * 3];
			if (Number.isNaN(low)) continue;
			const top = y(rms ? cols[i * 3 + 2] : cols[i * 3 + 1]);
			const bottom = y(rms ? -cols[i * 3 + 2] : low);
			ctx.rect(i, top, 1, Math.max(1, bottom - top));
		}
		ctx.fill();
	}
	ctx.globalAlpha = 1;
}

/** The part of a strip in view, drawn with its waveform: where it starts in the strip and how
    wide, in pixels, and seconds into its file there and a pixel; null when none of it is. The
    strip starts `x` pixels into a lane `lane` wide, `length` frames long and `offset` into its
    file, at `zoom` pixels a frame and `rate` frames a second. */
export function waveSpan(x: number, length: number, offset: number, zoom: number, rate: number, lane: number) {
	const left = Math.floor(Math.max(0, -x));
	const right = Math.ceil(Math.min(length * zoom, lane - x));
	if (right - left < 1 || zoom <= 0 || rate <= 0) return null;
	return { left, width: right - left, from: (offset + left / zoom) / rate, per: 1 / (zoom * rate) };
}
