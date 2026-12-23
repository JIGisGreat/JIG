/* A sequence's playing (docs/editors/sequencer.md#playing), one per sequence open, shared by the
   Video Sequencers and Timelines showing it (`open-sequence.svelte.ts`): the frame played to,
   counted from 0 at the sequence's frame rate by the clock while it plays, so the strips' media
   follow it rather than lead it; looping over the sequence's range as Blender's playback does,
   and Blender's actions (a frame on or back, the start and the end, the cut before or after). */

export interface Range {
	rate: number;
	start: number;
	/** The frame after the last. */
	end: number;
}

export class SequencePlayer {
	playing = $state(false);
	frame = $state(0);
	/** How many times it's been moved to a frame, so playing past markers (`marker-runs.ts`)
	    tells a jump from playing on. */
	moves = 0;
	/** Called when it stops or is moved, to keep where it is. */
	onrest: (frame: number) => void = () => {};
	private from = { time: 0, frame: 0 };
	private raf = 0;

	constructor(private range: () => Range) {}

	/** Any frame from 0, past the end too, as Blender's current frame goes anywhere. */
	private clamp(frame: number): number {
		return Math.max(0, Math.round(frame));
	}

	toggle(): void {
		if (this.playing) this.pause();
		else this.play();
	}

	play(): void {
		const { start, end } = this.range();
		if (end <= start) return;
		if (this.frame < start || this.frame >= end - 1) this.frame = start;
		this.from = { time: performance.now(), frame: this.frame };
		this.playing = true;
		const tick = (now: number) => {
			if (!this.playing) return;
			const r = this.range();
			let f = this.from.frame + Math.floor(((now - this.from.time) / 1000) * r.rate);
			if (f >= r.end) {
				// Round again from the start, as Blender's playback loops.
				this.from = { time: now, frame: r.start };
				f = r.start;
			}
			this.frame = f;
			this.raf = requestAnimationFrame(tick);
		};
		this.raf = requestAnimationFrame(tick);
	}

	pause(): void {
		if (!this.playing) return;
		this.playing = false;
		cancelAnimationFrame(this.raf);
		this.onrest(this.frame);
	}

	/** Go to a frame, playing on from there if it was playing. */
	toFrame(frame: number): void {
		this.moves++;
		this.frame = this.clamp(frame);
		if (this.playing) this.from = { time: performance.now(), frame: this.frame };
		else this.onrest(this.frame);
	}

	step(by: number): void {
		this.pause();
		this.toFrame(this.frame + by);
	}

	toStart(): void {
		this.pause();
		this.toFrame(this.range().start);
	}

	toEnd(): void {
		this.pause();
		const { start, end } = this.range();
		this.toFrame(Math.max(start, end - 1));
	}

	/** The cut before or after the frame (Up and Down), as Blender's Jump to Keyframe. */
	jump(cuts: number[], dir: 1 | -1): void {
		const to = dir > 0 ? cuts.find((c) => c > this.frame) : [...cuts].reverse().find((c) => c < this.frame);
		if (to !== undefined) {
			this.pause();
			this.toFrame(to);
		}
	}

	stop(): void {
		this.playing = false;
		cancelAnimationFrame(this.raf);
	}
}

/** The clock while nothing's shown: it never plays, as there's nothing to. */
export const idlePlayer = new SequencePlayer(() => ({ rate: 24, start: 0, end: 0 }));
