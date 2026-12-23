/* The Media Player's frames and times (docs/editors/video-player.md#playing): a time's frame at
   the media's frame rate, the time a step lands on, and Blender's timecode. A frame is counted
   from 0 here and shown from 1, as Blender's frames start at 1; a seek lands in the middle of
   its frame, so the browser shows that frame whatever it rounds. Sound alone has no frame rate,
   so it steps at Blender's default, 24. In and Out mark a stretch of frames, Out's included, and
   give the seconds into the clip a strip trimmed to them starts and ends at. No runes, so it's tested on its own
   (`video-time.test.ts`). */

/** The frame rate used where the media gives none (sound alone): Blender's default. */
export const FALLBACK_RATE = 24;

/** The frame rate to count in: the media's, or Blender's default. */
export const rateOf = (rate: number): number => (rate > 0 && Number.isFinite(rate) ? rate : FALLBACK_RATE);

/** The frame shown at a time, from 0. */
export const frameAt = (time: number, rate: number): number => Math.max(0, Math.floor(time * rateOf(rate) + 1e-3));

/** How many frames the media has. */
export const frameCount = (duration: number, rate: number): number => Math.max(1, Math.round(duration * rateOf(rate)));

/** The time a seek to a frame goes to: its middle, kept inside the media. */
export function timeOf(frame: number, rate: number, duration: number): number {
	const last = frameCount(duration, rate) - 1;
	const f = Math.min(last, Math.max(0, Math.round(frame)));
	return Math.min((f + 0.5) / rateOf(rate), Math.max(0, duration - 1e-3));
}

/** Blender's SMPTE timecode, HH:MM:SS:FF, counting whole frames at the rate rounded (non-drop). */
export function timecode(time: number, rate: number): string {
	const per = Math.max(1, Math.round(rateOf(rate)));
	const n = frameAt(time, rate);
	const ff = n % per;
	const seconds = Math.floor(n / per);
	const two = (v: number) => String(v).padStart(2, '0');
	return `${two(Math.floor(seconds / 3600))}:${two(Math.floor(seconds / 60) % 60)}:${two(seconds % 60)}:${two(ff)}`;
}

/** Seconds into a clip a strip runs from and to: `from` left out at its start, `to` at its end. */
export interface ClipTrim {
	from?: number;
	to?: number;
}

/** The frames from In to Out, both included, from 0: the clip's edges where one isn't set. */
export function marked(markIn: number | null, markOut: number | null, frames: number): [number, number] {
	const last = Math.max(0, frames - 1);
	const first = Math.min(last, Math.max(0, markIn ?? 0));
	return [first, Math.min(last, Math.max(first, markOut ?? last))];
}

/** The stretch from In to Out as a strip's trim: from In's frame's start to the end of Out's. */
export function trimOf(markIn: number | null, markOut: number | null, rate: number, frames: number): ClipTrim {
	const [first, last] = marked(markIn, markOut, frames);
	const r = rateOf(rate);
	const trim: ClipTrim = {};
	if (first > 0) trim.from = first / r;
	if (last < frames - 1) trim.to = (last + 1) / r;
	return trim;
}
