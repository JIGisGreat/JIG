/* What the Sequencer's Preview draws and plays at a frame (docs/editors/sequencer.md#the-preview),
   as the engine compiles a sequence (`engine/jig/media/sequence_graph.py`): the strips that
   aren't muted, the video channels from V1 up, each strip at its time in its file, a
   cross-dissolve's two strips both shown over its frames (the first held past its end, the
   second before its start), and every sound strip at its Volume, crossfaded over its
   dissolves. No runes, so it's tested on its own (`compose.test.ts`). */

import { isPicture, timed, type SequenceInfo, type Strip } from './strips.ts';

export interface Shown {
	strip: Strip;
	/** A picture's opacity over what's under it; a sound's gain. */
	weight: number;
	/** Where in its file, in seconds: the middle of its frame, kept inside the file. */
	time: number;
}

export interface Frame {
	/** Lowest channel first, a dissolve's first strip before its second. */
	pictures: Shown[];
	sounds: Shown[];
}

/** Where a strip is in its file at a frame, in seconds. */
export function fileTime(s: Strip, frame: number, rate: number): number {
	if (!timed(s)) return 0;
	let f = s.offset + (frame - s.start);
	if (s.media_length > 0) f = Math.min(f, s.media_length - 1);
	return (Math.max(0, f) + 0.5) / rate;
}

/** The strips shown and heard at a frame, and how much. */
export function frameAt(info: Pick<SequenceInfo, 'strips' | 'transitions' | 'frame_rate'>, frame: number): Frame {
	const byId = new Map(info.strips.map((s) => [s.id, s]));
	const weight = new Map<string, number>();
	// A dissolve's first strip goes before its second in their channel.
	const order = new Map<string, number>();
	for (const s of info.strips) if (!s.mute && s.start <= frame && frame < s.end) weight.set(s.id, 1);
	for (const t of info.transitions) {
		const a = byId.get(t.a);
		const b = byId.get(t.b);
		if (!a || !b) continue;
		const from = a.end - t.before;
		if (frame < from || frame >= a.end + t.after) continue;
		const p = (frame - from + 0.5) / Math.max(1, t.before + t.after);
		const pair: [Strip, number][] = [[a, isPicture(a) ? 1 : 1 - p], [b, p]];
		pair.forEach(([s, w], i) => {
			if (s.mute) return;
			weight.set(s.id, w);
			order.set(s.id, i);
		});
	}
	const shown = [...weight].map(([id, w]) => {
		const strip = byId.get(id)!;
		return { strip, weight: w, time: fileTime(strip, frame, info.frame_rate) };
	});
	const pictures = shown
		.filter((x) => isPicture(x.strip))
		.sort((x, y) => x.strip.channel - y.strip.channel || (order.get(x.strip.id) ?? 0) - (order.get(y.strip.id) ?? 0));
	const sounds = shown.filter((x) => !isPicture(x.strip)).map((x) => ({ ...x, weight: x.weight * x.strip.volume }));
	return { pictures, sounds };
}

/** The strips to have ready about a frame: those shown within `before` frames back and `after`
    on, a dissolve's reach included. */
export function near(info: Pick<SequenceInfo, 'strips' | 'transitions'>, frame: number, before: number, after: number): Strip[] {
	const reach = new Map<string, [number, number]>();
	for (const t of info.transitions) {
		reach.set(t.a, [0, t.after]);
		reach.set(t.b, [t.before, reach.get(t.b)?.[1] ?? 0]);
	}
	return info.strips.filter((s) => {
		if (s.mute) return false;
		const [pre, post] = reach.get(s.id) ?? [0, 0];
		return s.start - pre <= frame + after && frame - before < s.end + post;
	});
}

/** Where a picture of a size goes in a frame of another: fitted whole and centred, as Blender's
    Scale to Fit and the engine's render fit it. */
export function fit(w: number, h: number, frameW: number, frameH: number): { x: number; y: number; width: number; height: number } {
	if (!w || !h) return { x: 0, y: 0, width: frameW, height: frameH };
	const scale = Math.min(frameW / w, frameH / h);
	const width = w * scale;
	const height = h * scale;
	return { x: (frameW - width) / 2, y: (frameH - height) / 2, width, height };
}
