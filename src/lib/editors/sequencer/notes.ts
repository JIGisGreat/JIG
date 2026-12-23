/* A MIDI strip's notes as the Video Sequencer draws them (docs/editors/sequencer.md#midi-strips),
   as a piano roll: each note a bar from when it starts to when it ends at the sequence's Tempo,
   higher notes higher, the file's lowest to highest pitch filling the strip. No runes, so it's
   tested on its own (`strips.test.ts`). */

/** A note as the engine gives it (docs/nodes/notes.md#notes), in beats when asked for one step a
    beat. */
export interface Note {
	pitch: number;
	start: number;
	length: number;
	velocity: number;
	channel: number;
}

/** A MIDI file's notes, as `GET /api/media/notes` gives them. */
export interface MidiNotes {
	notes: Note[];
	tempo: number;
	beats: number;
}

/** The fewest rows of pitches a strip is cut into, so a few notes aren't drawn as tall as it. */
const ROWS = 12;
/** Notes drawn at most, those in view, so a long file costs what a screen shows. */
const MOST = 4000;

export interface NoteBox {
	x: number;
	y: number;
	width: number;
	height: number;
}

/** Where each note in view is drawn on a canvas `width` by `height`, which starts `from` seconds
    into the file at `per` seconds a pixel, its beats at `tempo`. */
export function noteBoxes(notes: Note[], from: number, per: number, width: number, height: number, tempo: number): NoteBox[] {
	if (!notes.length || per <= 0 || tempo <= 0 || width <= 0 || height <= 0) return [];
	let low = 127;
	let high = 0;
	for (const n of notes) {
		low = Math.min(low, n.pitch);
		high = Math.max(high, n.pitch);
	}
	const rows = Math.max(ROWS, high - low + 1);
	const row = height / rows;
	// The pitches used in the middle of the strip when there are fewer than ROWS of them.
	const top = (rows - (high - low + 1)) / 2;
	const beat = 60 / tempo;
	const out: NoteBox[] = [];
	for (const n of notes) {
		const x = (n.start * beat - from) / per;
		const w = (n.length * beat) / per;
		// In order of when they start, as the engine gives them, so none after this is in view.
		if (x > width) break;
		if (x + w < 0) continue;
		out.push({ x, y: (top + high - n.pitch) * row, width: Math.max(1, w - 1), height: Math.max(1, row - 1) });
		if (out.length >= MOST) break;
	}
	return out;
}
