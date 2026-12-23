/* Dictation's sound (docs/editors/window/status-bar.md#dictation), without the page: the
   microphone's samples made 16 kHz mono for Whisper, where to cut a piece sent while speaking,
   whether a piece is only silence, and samples written as a WAV. Tested beside it (`npm run
   test:editor`). */

/** Whisper's rate, which the editor sends at, so the engine's FFmpeg has little to do. */
export const RATE = 16000;

/** Samples at one rate made 16 kHz, each output sample the mean of the span of input it stands
    for (a box filter, enough for speech), keeping its place between the batches pushed. */
export class Resampler {
	private rest = new Float32Array(0);
	// Which input sample `rest` starts at, and how many samples have been made, counted from the
	// start, so where a span falls doesn't depend on how the input came in batches.
	private offset = 0;
	private made = 0;
	private readonly ratio: number;

	constructor(from: number) {
		this.ratio = from / RATE;
	}

	push(input: Float32Array): Float32Array {
		const all = new Float32Array(this.rest.length + input.length);
		all.set(this.rest);
		all.set(input, this.rest.length);
		const out: number[] = [];
		for (;;) {
			const a = Math.floor(this.made * this.ratio) - this.offset;
			const b = Math.max(a + 1, Math.floor((this.made + 1) * this.ratio) - this.offset);
			if (b > all.length) break;
			let sum = 0;
			for (let i = a; i < b; i++) sum += all[i];
			out.push(sum / (b - a));
			this.made++;
		}
		const kept = Math.floor(this.made * this.ratio) - this.offset;
		this.rest = all.slice(kept);
		this.offset += kept;
		return Float32Array.from(out);
	}
}

/** The root mean square of samples: how loud they are, 0 to 1. */
export function loudness(samples: Float32Array, from = 0, to = samples.length): number {
	if (to <= from) return 0;
	let sum = 0;
	for (let i = from; i < to; i++) sum += samples[i] * samples[i];
	return Math.sqrt(sum / (to - from));
}

/** Where to cut samples into a piece and what follows: the middle of their quietest 20 ms in
    the stretch from `from` to the end, so a word is seldom cut in two. */
export function quietest(samples: Float32Array, from: number): number {
	const frame = RATE / 50;
	let best = samples.length;
	let least = Infinity;
	for (let i = Math.max(0, from); i + frame <= samples.length; i += frame / 2) {
		const l = loudness(samples, i, i + frame);
		if (l < least) (least = l), (best = i + frame / 2);
	}
	return best;
}

/** Pieces of samples joined end to end. */
export function joined(pieces: Float32Array[]): Float32Array {
	const all = new Float32Array(pieces.reduce((n, p) => n + p.length, 0));
	let at = 0;
	for (const p of pieces) all.set(p, at), (at += p.length);
	return all;
}

/** Samples written as a 16-bit mono WAV at 16 kHz. */
export function wav(samples: Float32Array): Uint8Array<ArrayBuffer> {
	const bytes = new Uint8Array(44 + samples.length * 2);
	const v = new DataView(bytes.buffer);
	const text = (at: number, s: string) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
	text(0, 'RIFF');
	v.setUint32(4, 36 + samples.length * 2, true);
	text(8, 'WAVEfmt ');
	v.setUint32(16, 16, true);
	v.setUint16(20, 1, true); // PCM
	v.setUint16(22, 1, true); // mono
	v.setUint32(24, RATE, true);
	v.setUint32(28, RATE * 2, true);
	v.setUint16(32, 2, true);
	v.setUint16(34, 16, true);
	text(36, 'data');
	v.setUint32(40, samples.length * 2, true);
	for (let i = 0; i < samples.length; i++) {
		const s = Math.max(-1, Math.min(1, samples[i]));
		v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
	}
	return bytes;
}
