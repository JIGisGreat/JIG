/* One node editor area's live runs
   (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). Once an edit settles, a run
   goes at once, replacing the area's last. While a value is dragged, one goes only when the last
   has ended, with the value as it is then, so runs keep their own pace; and none goes while runs
   are slower than `KEEP_UP_MS`, the drag's value running once it's let go. */

/** A live run slower than this, start to end, waits for a drag to be let go. */
export const KEEP_UP_MS = 250;

export interface LiveRuns {
	/** Start a live run; its id, or undefined when none started. */
	start(): Promise<string | undefined>;
	/** Resolves once the run has ended. */
	ended(id: string): Promise<void>;
}

export class LivePacer {
	/** The run a drag sent, until it ends. */
	private going: Promise<void> | null = null;
	/** What a drag would send once `going` ends. */
	private waiting: string | null = null;
	/** The last run's key, while it's a drag's: letting go with the same value runs nothing. */
	private dragged: string | null = null;
	/** How long the last run took, start to end. */
	private last_ms = 0;

	private runs: LiveRuns;
	private now: () => number;

	constructor(runs: LiveRuns, now = () => performance.now()) {
		this.runs = runs;
		this.now = now;
	}

	/** What runs is now `key`; `dragging` while a button is held. */
	request(key: string, dragging: boolean): void {
		if (!dragging) {
			this.waiting = null;
			const same = this.dragged === key;
			this.dragged = null;
			if (!same) void this.send(key, false);
			return;
		}
		if (this.last_ms > KEEP_UP_MS) return;
		if (this.going) this.waiting = key;
		else void this.send(key, true);
	}

	private async send(key: string, dragging: boolean): Promise<void> {
		const began = this.now();
		const done = (async () => {
			const id = await this.runs.start();
			if (id) await this.runs.ended(id);
		})();
		if (dragging) {
			this.dragged = key;
			this.going = done;
		}
		await done;
		this.last_ms = this.now() - began;
		if (!dragging || this.going !== done) return;
		this.going = null;
		const next = this.waiting;
		this.waiting = null;
		if (next !== null && next !== key) this.request(next, true);
	}
}
