/* Time along a ruler (docs/editors/timeline.md#frames-seconds-or-steps): frames counted from 1 as
   Blender shows them, seconds as Blender's Show Seconds (`m:ss+ff`), or steps, beats at a Tempo
   with Steps per Beat counted `beat.step` from 1, which audio and animation count in (F41). The
   ruler's ticks in each, a frame said in each, and the steps near a frame for snapping to. */

export type Units = 'frames' | 'seconds' | 'steps';

/** What a ruler counts by: the sequence's frame rate, Tempo and Steps per Beat. */
export interface Clock {
	rate: number;
	tempo: number;
	steps_per_beat: number;
}

export interface Tick {
	/** Where, in frames from 0; a step's may fall between frames. */
	frame: number;
	label: string;
}

/** Ticks are at least this many pixels apart. */
export const TICK_PX = 64;

const FRAME_STEPS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000];
const SECOND_STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600];

/** A step's length in frames. */
export const stepFrames = (c: Clock): number => (c.rate * 60) / (Math.max(1e-6, c.tempo) * Math.max(1, c.steps_per_beat));

/** A frame said in units: `12`, `0:01+08`, `4.2`. */
export function said(frame: number, units: Units, c: Clock): string {
	if (units === 'seconds') {
		const rate = Math.max(1, Math.round(c.rate));
		const whole = Math.floor(frame / rate);
		const ff = Math.round(frame - whole * rate);
		const mm = Math.floor(whole / 60);
		const ss = String(whole % 60).padStart(2, '0');
		return ff ? `${mm}:${ss}+${String(ff).padStart(2, '0')}` : `${mm}:${ss}`;
	}
	if (units === 'steps') {
		const step = Math.floor(frame / stepFrames(c) + 1e-6);
		const per = Math.max(1, c.steps_per_beat);
		const beat = Math.floor(step / per) + 1;
		const s = (step % per) + 1;
		return s === 1 ? String(beat) : `${beat}.${s}`;
	}
	return String(Math.round(frame) + 1);
}

/** The ticks between two frames at a zoom (pixels a frame), at least `TICK_PX` apart. */
export function ticks(from: number, to: number, zoom: number, units: Units, c: Clock): Tick[] {
	const out: Tick[] = [];
	const z = Math.max(zoom, 1e-6);
	if (units === 'frames') {
		const step = FRAME_STEPS.find((s) => s * z >= TICK_PX) ?? FRAME_STEPS[FRAME_STEPS.length - 1];
		// Shown from 1, so at 1, 10, 20… as Blender's: frame d − 1.
		for (let d = Math.max(step, Math.ceil((from + 1) / step) * step); d <= to + 1 && out.length < 400; d += step) out.push({ frame: d - 1, label: String(d) });
		if (from <= 0 && step > 1) out.unshift({ frame: 0, label: '1' });
		return out;
	}
	if (units === 'seconds') {
		const rate = Math.max(1, Math.round(c.rate));
		// Under a second, frames of it; then whole seconds.
		const each = [...FRAME_STEPS.filter((f) => f < rate && rate % f === 0), ...SECOND_STEPS.map((s) => s * rate)];
		const step = each.find((f) => f * z >= TICK_PX) ?? each[each.length - 1];
		for (let f = Math.max(0, Math.ceil(from / step) * step); f <= to && out.length < 400; f += step) out.push({ frame: f, label: said(f, 'seconds', c) });
		return out;
	}
	const sf = stepFrames(c);
	const per = Math.max(1, c.steps_per_beat);
	// A step, two when they divide a beat, a beat, then beats doubling.
	const each = [...new Set([1, ...(per % 2 === 0 ? [2] : []), per, ...[2, 4, 8, 16, 32, 64, 128, 256, 512, 1024].map((n) => n * per)])].sort((a, b) => a - b);
	const step = each.find((n) => n * sf * z >= TICK_PX) ?? each[each.length - 1];
	for (let n = Math.max(0, Math.ceil(from / sf / step) * step); n * sf <= to && out.length < 400; n += step) out.push({ frame: n * sf, label: said(n * sf, 'steps', c) });
	return out;
}

/** The nearest step to a frame, as a whole frame. */
export const nearestStep = (frame: number, c: Clock): number => {
	const sf = stepFrames(c);
	return Math.round(Math.round(frame / sf) * sf);
};

/** The steps between two frames, as whole frames, for snapping to; none when they'd be closer
    than `minFrames`, where snapping to them would be snapping to every frame. */
export function stepsIn(from: number, to: number, c: Clock, minFrames = 2): number[] {
	const sf = stepFrames(c);
	if (sf < minFrames) return [];
	const out: number[] = [];
	for (let n = Math.max(0, Math.ceil(from / sf)); n * sf <= to && out.length < 2000; n++) out.push(Math.round(n * sf));
	return out;
}
