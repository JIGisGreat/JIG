/* Which markers playback passed (docs/editors/timeline.md#markers-that-run-workflows), from one
   look at the clock to the next: those it reached going on, round the loop too, and one it
   started on. A frame typed, stepped to or scrubbed to passes none, as nothing was played past.
   No runes, so it's tested on its own (`marker-runs.test.ts`). */

/** The clock as last seen: where it was, whether it played, and how many times it was moved. */
export interface Seen {
	frame: number;
	playing: boolean;
	moves: number;
}

/** The frames of `marks` played past between `was` and `now`, in a range that loops at `end`. */
export function passed(was: Seen, now: Seen, marks: number[], range: { start: number; end: number }): number[] {
	if (!now.playing) return [];
	const f = now.frame;
	// Started here: the frame it starts on is played.
	if (!was.playing) return marks.filter((m) => m === f);
	// Moved while playing: nothing between was played.
	if (was.moves !== now.moves) return [];
	if (f > was.frame) return marks.filter((m) => m > was.frame && m <= f);
	// Round the loop: on to the end, then from the start.
	if (f < was.frame) return marks.filter((m) => (m > was.frame && m < range.end) || (m >= range.start && m <= f));
	return [];
}
