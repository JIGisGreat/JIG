/* A sequence as the Video Sequencer edits it (docs/editors/sequencer.md): Sequence Info's answer,
   and what needs no page: the strips linked with others, where a move or a trim lands, whether
   it overlaps (drawn dashed: the engine shuffles it up), and snapping to the strips' ends and
   the playhead, and a clip's In and Out in the sequence's frames. Frames are counted from 0, as the file counts them. No runes, so it's tested on
   its own (`strips.test.ts`). */

import type { Binding } from '#lib/graph/bindings.ts';

export type StripKind = 'movie' | 'sound' | 'image' | 'colour';

export interface Strip {
	id: string;
	kind: StripKind;
	channel: number;
	start: number;
	length: number;
	end: number;
	offset: number;
	name: string;
	/** The file's path, from the files folder where it's in it. */
	source: string | null;
	colour: string;
	volume: number;
	mute: boolean;
	link: string | null;
	/** The file's length in frames, 0 when it isn't known. */
	media_length: number;
	track: string;
}

export interface Transition {
	id: string;
	a: string;
	b: string;
	before: number;
	after: number;
	length: number;
}

/** What a marker runs as playback passes it (docs/editors/timeline.md#markers-that-run-workflows). */
export interface MarkerRun {
	workflow: string;
	inputs: Record<string, Binding>;
}

export interface Marker {
	id: string;
	name: string;
	frame: number;
	colour: string;
	run?: MarkerRun;
	/** Whether this JIG set what it runs, so it runs; one from elsewhere waits to be allowed. */
	allowed?: boolean;
}

/** Sequence Info's answer (`GET /api/sequences/info`), an edit's too. */
export interface SequenceInfo {
	path: string;
	name: string;
	frame_rate: number;
	width: number;
	height: number;
	start: number;
	end: number;
	frames: number;
	duration: number;
	video_channels: number;
	audio_channels: number;
	tempo: number;
	steps_per_beat: number;
	strips: Strip[];
	transitions: Transition[];
	markers: Marker[];
	/** An edit's: the strips it added. */
	added?: string[];
}

/** The engine's highest channel in each section. */
export const CHANNELS = 128;

/** In a video channel; a sound strip is in an audio channel. */
export const isPicture = (s: Pick<Strip, 'kind'>): boolean => s.kind !== 'sound';

/** MIDI files, which make sound strips drawn with their notes (docs/nodes/notes.md#in-a-sequence). */
export const MIDI_EXTENSIONS = ['.mid', '.midi'];

/** Whether a file is MIDI, by its extension. */
export const isMidiPath = (path: string): boolean => MIDI_EXTENSIONS.some((x) => path.toLowerCase().endsWith(x));

/** Whether a strip reads frames from a file, so it has an Offset and a file's end. */
export const timed = (s: Pick<Strip, 'kind'>): boolean => s.kind === 'movie' || s.kind === 'sound';

/** The strips named and those linked with them, as the engine edits them. */
export function withLinked(strips: Strip[], ids: Iterable<string>): Set<string> {
	const named = new Set(ids);
	const links = new Set(strips.filter((s) => named.has(s.id) && s.link).map((s) => s.link));
	return new Set(strips.filter((s) => named.has(s.id) || (s.link && links.has(s.link))).map((s) => s.id));
}

/** A strip where it would be, moved or trimmed. */
export interface Placed {
	id: string;
	picture: boolean;
	channel: number;
	start: number;
	end: number;
}

const placed = (s: Strip): Placed => ({ id: s.id, picture: isPicture(s), channel: s.channel, start: s.start, end: s.end });

/** The strips `ids` moved by frames and channels, as G moves them. */
export const moved = (strips: Strip[], ids: Set<string>, frames: number, channels: number): Placed[] =>
	strips.filter((s) => ids.has(s.id)).map((s) => ({ ...placed(s), start: s.start + frames, end: s.end + frames, channel: s.channel + channels }));

/** Whether strips placed so would overlap the others, or leave the channels there are. */
export function collides(strips: Strip[], at: Placed[]): boolean {
	const mine = new Set(at.map((p) => p.id));
	const others = strips.filter((s) => !mine.has(s.id)).map(placed);
	return at.some((p) =>
		p.channel < 1 || p.channel > CHANNELS || p.start < 0 ||
		others.some((o) => o.picture === p.picture && o.channel === p.channel && o.start < p.end && p.start < o.end)
	);
}

/** A strip's start, length and offset with one end dragged by `frames`: never shorter than a
    frame, nor before its file's start or past its end. */
export function trimmed(s: Strip, side: 'start' | 'end', frames: number): { start: number; length: number; offset: number } {
	const room = timed(s) && s.media_length > 0 ? s.media_length - s.offset - s.length : Infinity;
	if (side === 'end') {
		const by = Math.min(Math.max(frames, 1 - s.length), room);
		return { start: s.start, length: s.length + by, offset: s.offset };
	}
	const back = timed(s) ? s.offset : Infinity;
	const by = Math.min(Math.max(frames, -back, -s.start), s.length - 1);
	return { start: s.start + by, length: s.length - by, offset: timed(s) ? s.offset + by : s.offset };
}

/** The frames a move or a trim snaps to: every strip's ends but those moved, the playhead and
    the sequence's start. */
export function snapTargets(info: Pick<SequenceInfo, 'strips' | 'start'>, moving: Set<string>, playhead: number): number[] {
	const out = new Set<number>([playhead, info.start]);
	for (const s of info.strips) {
		if (moving.has(s.id)) continue;
		out.add(s.start);
		out.add(s.end);
	}
	return [...out];
}

/** The frames to move by so one of `edges`, moved by `by`, lands on a target within
    `tolerance` frames, the nearest; `by` when none is. */
export function snapped(by: number, edges: number[], targets: number[], tolerance: number): number {
	let best = by;
	let gap = tolerance + 1e-9;
	for (const e of edges) {
		for (const t of targets) {
			const d = Math.abs(t - (e + by));
			if (d < gap) {
				gap = d;
				best = t - e;
			}
		}
	}
	return best;
}

/** The frames where a strip starts or ends, in order: Up and Down jump between them. */
export function cuts(strips: Strip[]): number[] {
	return [...new Set(strips.flatMap((s) => [s.start, s.end]))].sort((a, b) => a - b);
}

/** Two strips that meet in a channel, the first ending where the second starts: a
    cross-dissolve's. */
export function meeting(strips: Strip[], ids: Set<string>): [Strip, Strip] | null {
	const chosen = strips.filter((s) => ids.has(s.id));
	for (const a of chosen) {
		const b = chosen.find((x) => x !== a && isPicture(x) === isPicture(a) && x.channel === a.channel && x.start === a.end);
		if (b) return [a, b];
	}
	return null;
}

/** What its rulers count by: its frame rate, Tempo and Steps per Beat. */
export const clockOf = (info: Pick<SequenceInfo, 'frame_rate' | 'tempo' | 'steps_per_beat'> | null) => ({
	rate: info?.frame_rate || 24,
	tempo: info?.tempo || 120,
	steps_per_beat: info?.steps_per_beat || 4
});

/** A clip's trim, seconds into it (`video/video-time.ts`'s `trimOf`), as Add Strip's Offset and
    Length in the sequence's frames: Length 0, the rest of the file, when it runs to the end. */
export function trimFrames(trim: { from?: number; to?: number }, rate: number): { offset: number; length: number } {
	const offset = trim.from ? Math.round(trim.from * rate) : 0;
	return { offset, length: trim.to === undefined ? 0 : Math.max(1, Math.round(trim.to * rate) - offset) };
}
